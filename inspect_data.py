
import pandas as pd
from pathlib import Path

file_path = Path("src/data/AEFS_requests_2025_11.csv")

if file_path.exists():
    df = pd.read_csv(file_path)

    print("FIRST FIVE ROWS:")
    print(
        df.drop(columns=["RESIDENT", "MOBILE"], errors="ignore")
          .head()
          .to_string(index=False)
    )

    print("\nCOLUMN NAMES:")
    print(df.columns.tolist())

    print("\nTOTAL ROWS:")
    print(len(df))

else:
    print("Dataset not found:", file_path)
