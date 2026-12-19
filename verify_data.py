"""Verify 12 monthly runs, row reconciliation, rejects and uniqueness."""
from __future__ import annotations
import duckdb
from load_data import DB_PATH, monthly_files

def main() -> None:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        tables = {row[0] for row in con.execute("SHOW TABLES").fetchall()}
        missing = {"requests", "rejects", "run_log"} - tables
        if missing:
            raise AssertionError(f"Missing tables: {sorted(missing)}")

        log = con.execute("""SELECT file_name, rows_read, rows_loaded, rows_set_aside
                             FROM run_log ORDER BY file_name""").fetchdf()
        expected = {p.name for p in monthly_files()}
        actual = set(log.file_name.tolist())
        if len(log) != 12 or actual != expected:
            raise AssertionError(
                f"Expected 12 distinct monthly run-log rows; found {len(log)}"
            )
        if (log.rows_read != log.rows_loaded + log.rows_set_aside).any():
            raise AssertionError("At least one monthly file failed row reconciliation")

        missing_reasons = con.execute("""SELECT COUNT(*) FROM rejects
            WHERE reason_code IS NULL OR TRIM(reason_code) = ''
               OR reason_detail IS NULL OR TRIM(reason_detail) = ''""").fetchone()[0]
        if missing_reasons:
            raise AssertionError(f"{missing_reasons} rejected rows lack reason codes")

        source_columns = [
            row[0] for row in con.execute("DESCRIBE requests").fetchall()
            if row[0] != "source_file"
        ]
        quoted = ", ".join('"' + column.replace('"', '""') + '"' for column in source_columns)
        duplicate_extras = con.execute(
            f"SELECT COALESCE(SUM(n - 1), 0) FROM "
            f"(SELECT COUNT(*) AS n FROM requests GROUP BY {quoted} HAVING COUNT(*) > 1)"
        ).fetchone()[0]
        if duplicate_extras:
            raise AssertionError(
                f"Found {duplicate_extras} duplicate accepted records across months"
            )

        counts = con.execute("""SELECT
            (SELECT COUNT(*) FROM requests),
            (SELECT COUNT(*) FROM rejects),
            (SELECT COUNT(*) FROM run_log)""").fetchone()
        expected_counts = (
            int(log.rows_loaded.sum()), int(log.rows_set_aside.sum()), 12
        )
        if counts != expected_counts:
            raise AssertionError(f"Table counts {counts} do not match run log {expected_counts}")

        print("VERIFICATION PASSED")
        print("Monthly files logged:", len(log))
        print("Rows read:", int(log.rows_read.sum()))
        print("Rows loaded:", counts[0])
        print("Rows set aside:", counts[1])
        print("Reject reason codes, per-file reconciliation and uniqueness: verified")
    finally:
        con.close()

if __name__ == "__main__":
    main()
