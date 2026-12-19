# CivicPulse

Data Foundation and Service Analytics

## Client
Aravali Estates Facility Services Private Limited

## Project Objective
Analyze service requests, site performance, SLA compliance and contract-specific penalties. Contract-specific breach and penalty calculations must use the approved site contract terms and remain separate from generic data-quality checks.

## Technology Stack
- Python 3.11+
- DuckDB
- Pandas
- Polars
- Streamlit
- Docker

## Monthly Data Pipeline

Place all 12 monthly request CSV files in `src/data/`. Keep source CSVs and the DuckDB database private; they are excluded from Git by `.gitignore`.

Run the monthly pipeline:

```bash
python -m src.pipeline
```

The pipeline writes three tables:
- `requests`: accepted records, preserving source columns and adding `source_file`.
- `rejects`: rejected source records, preserving all original fields and adding `reason_code`, `reason_detail`, and `source_file`.
- `run_log`: one row per monthly file with rows read, loaded, and rejected.

Every source row is accounted for: `rows_read = rows_loaded + rows_rejected`. Re-running a monthly file replaces only that file's existing records and log row, preventing duplicate accumulation.

## Verification

After loading all 12 months, run:

```bash
python verify_data.py
python test_repeat_load.py
```

The verifier checks all 12 run-log rows, row reconciliation, table counts, and reject reason codes. The repeat-load test reloads one month and asserts that accepted, rejected, and run-log counts stay unchanged.

## Reject reason codes

- `MISSING_REQ_NO`
- `MISSING_RAISED_ON`
- `INVALID_RAISED_ON`
- `INVALID_COMPLETED_ON`
- `COMPLETED_BEFORE_RAISED`
- `MISSING_CATEGORY`
- `MISSING_SITE`
- `MISSING_STATUS`
- `MISSING_PRIORITY`
- `CONFLICTING_DUPLICATE_REQ_NO`
- `EXACT_DUPLICATE_ROW`

A blank completion date is allowed because a request may still be open. The loader does not infer SLA breaches or penalty exposure from elapsed time; those calculations require approved contract-specific rules.

## Team Roles
1. Loader - Hirva Kansara
2. Checks - Sri Pujitha Teki
3. Warehouse - Rakhee Singh
4. Measures - Sheba Ainembabazi
5. Dashboard - Rakhee Singh
6. Report - Hirva Kansara

## Notes
These are explicit data-quality screening rules for the supplied monthly files. Confirm any additional mandatory-field or business-rule requirements with the project mentor before treating them as contractual violations.
