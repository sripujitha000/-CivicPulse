
import duckdb
import pandas as pd

# Connect to DuckDB in read-only mode
con = duckdb.connect("civicpulse.duckdb", read_only=True)

# Load records into a DataFrame
df = con.execute("SELECT * FROM requests").fetchdf()

print("=" * 55)
print("          CIVICPULSE DATA QUALITY REPORT")
print("=" * 55)

# 1. Total records and columns
print("\n1. DATASET OVERVIEW")
print("Total records:", len(df))
print("Total columns:", len(df.columns))
print("Columns:", list(df.columns))

# 2. Missing values
print("\n2. MISSING VALUES")
missing = df.isnull().sum()
print(missing[missing > 0] if missing.any() else "No missing values found.")

# 3. Duplicate request numbers
print("\n3. DUPLICATE REQUEST NUMBERS")
if "REQ_NO" in df.columns:
    duplicates = df["REQ_NO"].duplicated().sum()
    print("Duplicate REQ_NO records:", duplicates)
else:
    print("REQ_NO column not found.")

# 4. Date validation
print("\n4. DATE VALIDATION")

for column in ["RAISED_ON", "COMPLETED_ON"]:
    if column in df.columns:
        parsed = pd.to_datetime(
            df[column], errors="coerce", format="mixed", dayfirst=True
        )
        invalid = df[column].notna() & parsed.isna()
        print(f"{column} - invalid dates:", invalid.sum())
    else:
        print(f"{column} column not found.")

# 5. Status distribution
print("\n5. REQUEST STATUS DISTRIBUTION")
if "STATUS" in df.columns:
    print(df["STATUS"].value_counts(dropna=False))

# 6. Category distribution
print("\n6. REQUEST CATEGORY DISTRIBUTION")
if "CATEGORY" in df.columns:
    print(df["CATEGORY"].value_counts(dropna=False))

# 7. Monthly loading history
print("\n7. MONTHLY LOADING LOG")
print(con.execute("SELECT * FROM run_log ORDER BY file_name").fetchdf())

print("\n" + "=" * 55)
print("          DATA QUALITY CHECK COMPLETED")
print("=" * 55)

con.close()
