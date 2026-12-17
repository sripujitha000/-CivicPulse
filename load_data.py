
import pandas as pd
import duckdb
from pathlib import Path
from datetime import datetime

# 1. File locations
DATA_FOLDER = Path("src/data")
FILE_PATH = DATA_FOLDER / "AEFS_requests_2025_11.csv"
DB_PATH = "civicpulse.duckdb"

if not FILE_PATH.exists():
    raise FileNotFoundError(f"File not found: {FILE_PATH}")

# 2. Read monthly CSV
df = pd.read_csv(FILE_PATH)
rows_read = len(df)

print("File:", FILE_PATH.name)
print("Rows read:", rows_read)

# 3. Check required column
if "REQ_NO" not in df.columns:
    raise ValueError("REQ_NO column is missing")

# 4. Identify conflicting duplicate request numbers
comparison_columns = [
    col for col in df.columns if col != "REQ_NO"
]

duplicate_rows = df[
    df.duplicated(subset=["REQ_NO"], keep=False)
]

conflicting_ids = []

for request_id, group in duplicate_rows.groupby(
    "REQ_NO", dropna=False
):
    if group[comparison_columns].nunique(
        dropna=False
    ).gt(1).any():
        conflicting_ids.append(request_id)

conflict_mask = df["REQ_NO"].isin(conflicting_ids)

conflicts = df[conflict_mask].copy()
conflicts["set_aside_reason"] = (
    "Conflicting duplicate request number - manual review"
)

# 5. Identify exact duplicate rows among remaining records
remaining = df[~conflict_mask].copy()

exact_mask = remaining.duplicated(keep="first")

exact_duplicates = remaining[exact_mask].copy()
exact_duplicates["set_aside_reason"] = "Exact duplicate row"

loaded = remaining[~exact_mask].copy()

# 6. Combine records set aside
set_aside = pd.concat(
    [conflicts, exact_duplicates],
    ignore_index=True
)

rows_loaded = len(loaded)
rows_set_aside = len(set_aside)

if rows_read != rows_loaded + rows_set_aside:
    raise ValueError("Row count reconciliation failed")

# 7. Add source filename
loaded["source_file"] = FILE_PATH.name
set_aside["source_file"] = FILE_PATH.name

# 8. Connect to DuckDB
con = duckdb.connect(DB_PATH)

try:
    # IMPORTANT: Register DataFrames before using them in SQL
    con.register("loaded_data", loaded)
    con.register("set_aside_data", set_aside)

    con.execute("BEGIN TRANSACTION")

    # 9. Create tables
    con.execute("""
        CREATE TABLE IF NOT EXISTS requests_day9 AS
        SELECT * FROM loaded_data WHERE FALSE
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS set_aside_day9 AS
        SELECT * FROM set_aside_data WHERE FALSE
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS run_log_day9 (
            file_name VARCHAR,
            run_time TIMESTAMP,
            rows_read INTEGER,
            rows_loaded INTEGER,
            rows_set_aside INTEGER
        )
    """)

    # 10. Prevent duplicate results when rerunning
    con.execute(
        "DELETE FROM requests_day9 WHERE source_file = ?",
        [FILE_PATH.name]
    )

    con.execute(
        "DELETE FROM set_aside_day9 WHERE source_file = ?",
        [FILE_PATH.name]
    )

    con.execute(
        "DELETE FROM run_log_day9 WHERE file_name = ?",
        [FILE_PATH.name]
    )

    # 11. Insert records
    con.execute("""
        INSERT INTO requests_day9
        SELECT * FROM loaded_data
    """)

    con.execute("""
        INSERT INTO set_aside_day9
        SELECT * FROM set_aside_data
    """)

    # 12. Record run log
    con.execute("""
        INSERT INTO run_log_day9
        VALUES (?, ?, ?, ?, ?)
    """, [
        FILE_PATH.name,
        datetime.now(),
        rows_read,
        rows_loaded,
        rows_set_aside
    ])

    con.execute("COMMIT")

except Exception:
    con.execute("ROLLBACK")
    raise

finally:
    con.close()

# 13. Display results
print("\nMONTHLY LOAD COMPLETED")
print("Rows read:", rows_read)
print("Rows loaded:", rows_loaded)
print("Rows set aside:", rows_set_aside)
print("Total reconciled:", rows_loaded + rows_set_aside)
print("Database:", DB_PATH)
