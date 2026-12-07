
import duckdb

con = duckdb.connect("civicpulse.duckdb", read_only=True)

print("REQUESTS TABLE:")
print(con.execute("SELECT COUNT(*) FROM requests").fetchall())

print("\nRUN LOG:")
print(con.execute("SELECT * FROM run_log").fetchdf())

con.close()
