"""Idempotent 12-month CivicPulse loader with a reason-coded rejects table."""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "src" / "data"
DB_PATH = ROOT / "civicpulse.duckdb"
PATTERN = "AEFS_requests_20??_??.csv"
REQUIRED = {"REQ_NO", "RAISED_ON", "COMPLETED_ON", "CATEGORY", "SITE", "STATUS", "SOURCE", "RESIDENT", "MOBILE", "FLAT", "PRIORITY"}
DETAILS = {
    "MISSING_REQ_NO": "Request number is blank.",
    "MISSING_RAISED_ON": "Raised date is blank.",
    "INVALID_RAISED_ON": "Raised date cannot be parsed.",
    "INVALID_COMPLETED_ON": "Completed date is populated but cannot be parsed.",
    "COMPLETED_BEFORE_RAISED": "Completed date is earlier than raised date.",
    "MISSING_CATEGORY": "Category is blank.",
    "MISSING_SITE": "Site is blank.",
    "MISSING_STATUS": "Status is blank.",
    "MISSING_PRIORITY": "Priority is blank.",
    "CONFLICTING_DUPLICATE_REQ_NO": "Request number appears with conflicting row values.",
    "EXACT_DUPLICATE_ROW": "An identical row appears earlier in this monthly file.",
    "DUPLICATE_ACROSS_MONTHS": "An identical accepted record was already loaded from an earlier monthly file.",
}

def blank(s: pd.Series) -> pd.Series:
    return s.fillna("").astype(str).str.strip().eq("")

def parse_dates(s: pd.Series) -> pd.Series:
    values = s.fillna("").astype(str).str.strip().replace("", pd.NA)
    try:
        return pd.to_datetime(values, errors="coerce", dayfirst=True, format="mixed")
    except TypeError:
        return values.map(lambda v: pd.to_datetime(v, errors="coerce", dayfirst=True))

def monthly_files() -> list[Path]:
    files = sorted(DATA_DIR.glob(PATTERN))
    if len(files) != 12:
        raise ValueError(f"Expected 12 monthly CSV files in {DATA_DIR}; found {len(files)}")
    return files

def classify_file(path: Path):
    if not path.is_file():
        raise FileNotFoundError(path)
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing = REQUIRED - set(df.columns)
    if missing:
        raise ValueError(f"{path.name} missing required columns: {sorted(missing)}")
    reasons = pd.Series("", index=df.index, dtype=object)

    def reject(mask: pd.Series, code: str) -> None:
        mask = pd.Series(mask, index=df.index).fillna(False)
        reasons.loc[mask] = reasons.loc[mask].map(lambda old: f"{old}|{code}" if old else code)

    req_blank, raised_blank, completed_blank = blank(df.REQ_NO), blank(df.RAISED_ON), blank(df.COMPLETED_ON)
    raised, completed = parse_dates(df.RAISED_ON), parse_dates(df.COMPLETED_ON)
    reject(req_blank, "MISSING_REQ_NO")
    reject(raised_blank, "MISSING_RAISED_ON")
    reject(~raised_blank & raised.isna(), "INVALID_RAISED_ON")
    reject(~completed_blank & completed.isna(), "INVALID_COMPLETED_ON")
    reject(completed.notna() & raised.notna() & completed.lt(raised), "COMPLETED_BEFORE_RAISED")
    for col, code in (("CATEGORY", "MISSING_CATEGORY"), ("SITE", "MISSING_SITE"),
                      ("STATUS", "MISSING_STATUS"), ("PRIORITY", "MISSING_PRIORITY")):
        reject(blank(df[col]), code)

    duplicate_ids = df.loc[~req_blank & df.REQ_NO.duplicated(keep=False)]
    compare_cols = [c for c in df.columns if c != "REQ_NO"]
    conflicts = set()
    for req, group in duplicate_ids.groupby("REQ_NO", dropna=False):
        if group[compare_cols].nunique(dropna=False).gt(1).any():
            conflicts.add(str(req))
    if conflicts:
        reject(df.REQ_NO.astype(str).isin(conflicts), "CONFLICTING_DUPLICATE_REQ_NO")

    eligible = df.loc[reasons.eq("")]
    exact_dups = eligible.index[eligible.duplicated(keep="first")]
    reject(df.index.isin(exact_dups), "EXACT_DUPLICATE_ROW")

    rejected = df.loc[reasons.ne("")].copy()
    rejected["reason_code"] = reasons.loc[rejected.index]
    rejected["reason_detail"] = rejected.reason_code.map(
        lambda codes: " ".join(DETAILS[c] for c in codes.split("|"))
    )
    accepted = df.loc[reasons.eq("")].copy()
    accepted["source_file"] = path.name
    rejected["source_file"] = path.name
    read = len(df)
    if read != len(accepted) + len(rejected):
        raise AssertionError(f"Row reconciliation failed for {path.name}")
    return accepted, rejected, read

def ensure_tables(con, accepted: pd.DataFrame, rejected: pd.DataFrame) -> None:
    con.register("_a_schema", accepted.head(0))
    con.register("_r_schema", rejected.head(0))
    con.execute("CREATE TABLE IF NOT EXISTS requests AS SELECT * FROM _a_schema")
    con.execute("CREATE TABLE IF NOT EXISTS rejects AS SELECT * FROM _r_schema")
    con.execute("""CREATE TABLE IF NOT EXISTS run_log (
        file_name VARCHAR PRIMARY KEY, run_time TIMESTAMP,
        rows_read BIGINT, rows_loaded BIGINT, rows_set_aside BIGINT)""")
    con.unregister("_a_schema")
    con.unregister("_r_schema")

def load_file(con, path: Path) -> dict:
    accepted, rejected, read = classify_file(path)
    ensure_tables(con, accepted, rejected)

    # Compare only with earlier months. This preserves chronological ownership
    # when an earlier file is rerun after later files have already been loaded.
    source_columns = [column for column in accepted.columns if column != "source_file"]
    quoted_columns = ", ".join('"' + column.replace('"', '""') + '"' for column in source_columns)
    existing = con.execute(
        f"SELECT {quoted_columns} FROM requests WHERE source_file < ?",
        [path.name],
    ).fetchdf()
    existing_keys = set(existing.astype(str).itertuples(index=False, name=None))
    cross_month_mask = [
        tuple(row) in existing_keys
        for row in accepted[source_columns].astype(str).itertuples(index=False, name=None)
    ]
    if any(cross_month_mask):
        cross_month_rejects = accepted.loc[cross_month_mask].copy()
        cross_month_rejects["reason_code"] = "DUPLICATE_ACROSS_MONTHS"
        cross_month_rejects["reason_detail"] = DETAILS["DUPLICATE_ACROSS_MONTHS"]
        rejected = pd.concat([rejected, cross_month_rejects], ignore_index=True)
        accepted = accepted.loc[[not value for value in cross_month_mask]].copy()

    loaded, set_aside = len(accepted), len(rejected)
    if read != loaded + set_aside:
        raise AssertionError(f"Row reconciliation failed for {path.name}: {read} != {loaded} + {set_aside}")

    con.register("_accepted", accepted)
    con.register("_rejected", rejected)
    con.execute("BEGIN TRANSACTION")
    try:
        con.execute("DELETE FROM requests WHERE source_file = ?", [path.name])
        con.execute("DELETE FROM rejects WHERE source_file = ?", [path.name])
        con.execute("DELETE FROM run_log WHERE file_name = ?", [path.name])
        con.execute("INSERT INTO requests SELECT * FROM _accepted")
        con.execute("INSERT INTO rejects SELECT * FROM _rejected")
        con.execute("INSERT INTO run_log VALUES (?, ?, ?, ?, ?)",
                    [path.name, datetime.now(), read, loaded, set_aside])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.unregister("_accepted")
        con.unregister("_rejected")
    return {"file_name": path.name, "rows_read": read,
            "rows_loaded": loaded, "rows_set_aside": set_aside}

def load_all_files() -> list[dict]:
    results = []
    con = duckdb.connect(str(DB_PATH))
    try:
        for path in monthly_files():
            result = load_file(con, path)
            results.append(result)
            print(f"{path.name}: read={result['rows_read']}, loaded={result['rows_loaded']}, set_aside={result['rows_set_aside']}")
    finally:
        con.close()
    print("TOTALS:", {k: sum(int(r[k]) for r in results) for k in ("rows_read", "rows_loaded", "rows_set_aside")})
    return results

if __name__ == "__main__":
    load_all_files()
