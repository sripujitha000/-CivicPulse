
"""Verify monthly runs, rejects, source preservation and uniqueness."""
from __future__ import annotations

from collections import Counter
import duckdb
import pandas as pd

from load_data import DB_PATH, monthly_files


def main() -> None:
    con = duckdb.connect(str(DB_PATH), read_only=True)

    try:
        tables = {row[0] for row in con.execute("SHOW TABLES").fetchall()}
        missing = {"requests", "rejects", "run_log"} - tables

        if missing:
            raise AssertionError(f"Missing tables: {sorted(missing)}")

        log = con.execute("""
            SELECT file_name, rows_read, rows_loaded, rows_set_aside
            FROM run_log ORDER BY file_name
        """).fetchdf()

        files = monthly_files()
        expected = {p.name for p in files}
        actual = set(log.file_name.tolist())

        if len(log) != 12 or actual != expected:
            raise AssertionError("Expected 12 distinct monthly run-log rows")

        if (log.rows_read != log.rows_loaded + log.rows_set_aside).any():
            raise AssertionError("Monthly row reconciliation failed")

        missing_reasons = con.execute("""
            SELECT COUNT(*) FROM rejects
            WHERE reason_code IS NULL OR TRIM(reason_code) = ''
               OR reason_detail IS NULL OR TRIM(reason_detail) = ''
        """).fetchone()[0]

        if missing_reasons:
            raise AssertionError(
                f"{missing_reasons} rejected rows lack reason codes"
            )

        # Verify every rejected row matches an original CSV row.
        reject_columns = [
            row[0] for row in con.execute("DESCRIBE rejects").fetchall()
            if row[0] not in {"reason_code", "reason_detail", "source_file"}
        ]

        preservation_checked = 0

        for path in files:
            original = pd.read_csv(
                path, dtype=str, keep_default_na=False
            )

            if list(original.columns) != reject_columns:
                raise AssertionError(
                    f"Column mismatch in original file {path.name}"
                )

            stored_rows = con.execute(
                f"""SELECT {", ".join('"' + c.replace('"', '""') + '"' for c in reject_columns)}
                    FROM rejects WHERE source_file = ?""",
                [path.name],
            ).fetchall()

            original_rows = Counter(
                tuple(row) for row in original.itertuples(
                    index=False, name=None
                )
            )

            rejected_rows = Counter(
                tuple("" if value is None else str(value) for value in row)
                for row in stored_rows
            )

            for row, count in rejected_rows.items():
                if original_rows[row] < count:
                    raise AssertionError(
                        f"Rejected row was changed or not found in {path.name}: "
                        f"{row}"
                    )

            preservation_checked += sum(rejected_rows.values())

        # Check accepted-record uniqueness.
        source_columns = [
            row[0] for row in con.execute("DESCRIBE requests").fetchall()
            if row[0] != "source_file"
        ]

        quoted = ", ".join(
            '"' + column.replace('"', '""') + '"'
            for column in source_columns
        )

        duplicate_extras = con.execute(
            f"""SELECT COALESCE(SUM(n - 1), 0)
                FROM (
                    SELECT COUNT(*) AS n
                    FROM requests
                    GROUP BY {quoted}
                    HAVING COUNT(*) > 1
                )"""
        ).fetchone()[0]

        if duplicate_extras:
            raise AssertionError(
                f"Found {duplicate_extras} duplicate accepted records"
            )

        counts = con.execute("""
            SELECT
                (SELECT COUNT(*) FROM requests),
                (SELECT COUNT(*) FROM rejects),
                (SELECT COUNT(*) FROM run_log)
        """).fetchone()

        expected_counts = (
            int(log.rows_loaded.sum()),
            int(log.rows_set_aside.sum()),
            12,
        )

        if counts != expected_counts:
            raise AssertionError(
                f"Table counts {counts} do not match run log {expected_counts}"
            )

        print("VERIFICATION PASSED")
        print("Monthly files logged:", len(log))
        print("Rows read:", int(log.rows_read.sum()))
        print("Rows loaded:", counts[0])
        print("Rows set aside:", counts[1])
        print("Rejected source rows preserved:", preservation_checked)
        print("Reason codes, reconciliation, uniqueness and preservation: verified")

    finally:
        con.close()


if __name__ == "__main__":
    main()
