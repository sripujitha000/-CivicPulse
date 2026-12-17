
import duckdb

con = duckdb.connect("civicpulse.duckdb", read_only=True)

print("\n--- REQUESTS TABLE ---")
print(con.execute("""
    SELECT COUNT(*) AS total_loaded
    FROM requests_day9
""").fetchdf())

print("\n--- SET ASIDE TABLE ---")
print(con.execute("""
    SELECT COUNT(*) AS total_set_aside
    FROM set_aside_day9
""").fetchdf())

print("\n--- RUN LOG ---")
print(con.execute("""
    SELECT *
    FROM run_log_day9
""").fetchdf())

con.close()
