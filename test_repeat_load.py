"""Check that loading the same monthly file twice leaves row counts unchanged."""
from __future__ import annotations
import duckdb
from load_data import DB_PATH, load_file, monthly_files

def counts(con, table: str, key: str) -> dict:
    return dict(con.execute(
        f"SELECT {key}, COUNT(*) FROM {table} GROUP BY {key} ORDER BY {key}"
    ).fetchall())

def main() -> None:
    files = monthly_files()
    con = duckdb.connect(str(DB_PATH))
    try:
        if con.execute("SELECT COUNT(*) FROM run_log").fetchone()[0] != 12:
            raise AssertionError("Run python -m src.pipeline before this test.")
        before = {
            "requests": counts(con, "requests", "source_file"),
            "rejects": counts(con, "rejects", "source_file"),
            "run_log": counts(con, "run_log", "file_name"),
        }
        load_file(con, files[0])
        after = {
            "requests": counts(con, "requests", "source_file"),
            "rejects": counts(con, "rejects", "source_file"),
            "run_log": counts(con, "run_log", "file_name"),
        }
        if before != after:
            raise AssertionError(f"Repeat load changed counts: before={before}; after={after}")
        print("REPEAT-LOAD TEST PASSED:", files[0].name)
        print("Accepted, rejected and run-log counts are unchanged.")
    finally:
        con.close()

if __name__ == "__main__":
    main()
