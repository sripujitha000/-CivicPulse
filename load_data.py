
import pandas as pd
import duckdb
from pathlib import Path
from datetime import datetime

# 1. Locate the monthly CSV file
file_path = Path("src/data/AEFS_requests_2025_11.csv")

# 2. Read the CSV
df = pd.read_csv(file_path)

# 3. Count rows
rows_read = len(df)

# Do not invent rejection rules.
# Until the BRD defines validation rules, load all rows.
rows_to_load = df.copy()
rows_set_aside = 0

# 4. Connect to DuckDB
con = duckdb.connect("civicpulse.duckdb")

# 5. Create the requests table
con.register("monthly_data", rows_to_load)

con.execute("""
CREATE TABLE IF NOT EXISTS requests AS
SELECT * FROM monthly_data
WHERE 1 = 0
""")

con.execute("""
INSERT INTO requests
SELECT * FROM monthly_data
""")

# 6. Create the run log table
con.execute("""
CREATE TABLE IF NOT EXISTS run_log (
    file_name VARCHAR,
    run_time TIMESTAMP,
    rows_read INTEGER,
    rows_loaded INTEGER,
    rows_set_aside INTEGER
)
""")

# 7. Insert one run log entry
con.execute("""
INSERT INTO run_log VALUES (?, ?, ?, ?, ?)
""", [
    file_path.name,
    datetime.now(),
    rows_read,
    len(rows_to_load),
    rows_set_aside
])

# 8. Display results
print("Monthly file loaded successfully!")
print("Rows read:", rows_read)
print("Rows loaded:", len(rows_to_load))
print("Rows set aside:", rows_set_aside)

print("\nRun log:")
print(con.execute("SELECT * FROM run_log").fetchdf())

con.close()
