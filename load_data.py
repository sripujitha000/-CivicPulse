
import pandas as pd
import duckdb
from pathlib import Path
from datetime import datetime
import re

# Locate the data folder
data_folder = Path("src/data")

# Select only monthly CSV files (exclude the targets file)
files = sorted(
    file for file in data_folder.glob("AEFS_requests_*.csv")
    if re.fullmatch(r"AEFS_requests_\d{4}_\d{2}\.csv", file.name)
)

if not files:
    raise FileNotFoundError("No monthly CSV files found in src/data")

# Connect to DuckDB
con = duckdb.connect("civicpulse.duckdb")

# Reset tables so rerunning this script does not duplicate records
con.execute("DROP TABLE IF EXISTS requests")
con.execute("DROP TABLE IF EXISTS run_log")

con.execute("""
    CREATE TABLE run_log (
        file_name VARCHAR,
        run_time TIMESTAMP,
        rows_read INTEGER,
        rows_loaded INTEGER,
        rows_set_aside INTEGER
    )
""")

# Load each monthly CSV
for file_path in files:
    df = pd.read_csv(file_path)
    rows_read = len(df)

    # Load all rows until validation rules are approved
    con.register("monthly_data", df)

    if not con.execute("""
        SELECT COUNT(*) FROM information_schema.tables
        WHERE table_name = 'requests'
    """).fetchone()[0]:
        con.execute("""
            CREATE TABLE requests AS
            SELECT * FROM monthly_data
        """)
    else:
        con.execute("""
            INSERT INTO requests
            SELECT * FROM monthly_data
        """)

    con.unregister("monthly_data")

    con.execute("""
        INSERT INTO run_log VALUES (?, ?, ?, ?, ?)
    """, [
        file_path.name,
        datetime.now(),
        rows_read,
        rows_read,
        0
    ])

    print(f"Loaded {file_path.name}: {rows_read} rows")

# Display final results
total = con.execute("SELECT COUNT(*) FROM requests").fetchone()[0]

print("\nAll monthly files loaded successfully!")
print("Files loaded:", len(files))
print("Total rows:", total)
print("\nRun log:")
print(con.execute("SELECT * FROM run_log").fetchdf())

con.close()
