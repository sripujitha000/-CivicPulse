"""Verify 12 monthly runs, row reconciliation, and reject reason codes."""
from __future__ import annotations
import duckdb
from load_data import DB_PATH, monthly_files

def main() -> None:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        tables = {r[0] for r in con.execute("SHOW TABLES").fetchall()}
        missing = {"requests", "rejects", "run_log"} - tables
        if missing:
            raise AssertionError(f"Missing tables: {sorted(missing)}")
        log = con.execute("""SELECT file_name, rows_read, rows_loaded, rows_rejected
                             FROM run_log ORDER BY file_name""").fetchdf()
        expected = {p.name for p in monthly_files()}
        actual = set(log.file_name.tolist())
        if len(log) != 12 or actual != expected:
            raise AssertionError(f"Expected 12 distinct monthly run-log rows; got {len(log)}")
        if (log.rows_read != log.rows_loaded + log.rows_rejected).any():
            raise AssertionError("At least one monthly file failed row reconciliation")
        missing_reasons = con.execute("""SELECT COUNT(*) FROM rejects
            WHERE reason_code IS NULL OR TRIM(reason_code) = ''
               OR reason_detail IS NULL OR TRIM(reason_detail) = ''""").fetchone()[0]
        if missing_reasons:
            raise AssertionError(f"{missing_reasons} rejected rows lack reason codes")
        counts = con.execute("""SELECT
            (SELECT COUNT(*) FROM requests),
            (SELECT COUNT(*) FROM rejects),
            (SELECT COUNT(*) FROM run_log)""").fetchone()
        expected_counts = (int(log.rows_loaded.sum()), int(log.rows_rejected.sum()), 12)
        if counts != expected_counts:
            raise AssertionError(f"Table counts {counts} do not match run log {expected_counts}")
        print("VERIFICATION PASSED")
        print("Monthly files logged:", len(log))
        print("Rows read:", int(log.rows_read.sum()))
        print("Rows loaded:", counts[0])
        print("Rows rejected:", counts[1])
        print("Reject reason codes and per-file reconciliation: verified")
    finally:
        con.close()

if __name__ == "__main__":
    main()
