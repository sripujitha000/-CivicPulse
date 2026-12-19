# CivicPulse

Data Foundation and Service Analytics

## Client
Aravali Estates Facility Services Private Limited

## Project Objective
Analyze service requests, site performance, SLA compliance and contract-specific penalties. Contract-specific breach and penalty calculations must use approved site contract terms and remain separate from generic data-quality checks.

## Technology Stack
- Python 3.11+
- DuckDB
- Pandas
- Polars
- Streamlit
- Docker

## Monthly Data Pipeline

Place all 12 monthly request CSV files in `src/data/`. Keep source CSVs and the DuckDB database private; they are excluded from Git by `.gitignore`.

Run all monthly files:

```bash
python -m src.pipeline
```

The pipeline writes:
- `requests`: accepted records, retaining source columns and adding `source_file`.
- `rejects`: rejected source records, retaining all original columns and adding `reason_code`, `reason_detail`, and `source_file`.
- `run_log`: one row per monthly file with `rows_read`, `rows_loaded`, and `rows_set_aside`.

Every source row is accounted for: `rows_read = rows_loaded + rows_set_aside`. Re-running a month replaces that month's existing rows and run-log record rather than appending duplicates. Files are processed in filename order so duplicate handling is repeatable.

## Verification

After loading all 12 months, run:

```bash
python verify_data.py
python test_repeat_load.py
```

The verifier checks all 12 monthly run-log entries, row reconciliation, table counts, reject reason codes, and uniqueness of accepted records. The repeat-load test reloads one month and checks that its accepted, rejected, and run-log counts remain unchanged.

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
- `DUPLICATE_ACROSS_MONTHS`

A blank completion date is allowed because a request may still be open. This pipeline does not infer SLA breaches or penalty exposure from elapsed time; those calculations require approved contract-specific rules.

## Team Roles
1. Loader - Hirva Kansara
2. Checks - Sri Pujitha Teki
3. Warehouse - Rakhee Singh
4. Measures - Sheba Ainembabazi
5. Dashboard - Rakhee Singh
6. Report - Hirva Kansara

## Notes
These data-quality rules are explicit screening checks for the supplied monthly files. Confirm any additional mandatory-field or business-rule requirements with the project mentor before treating them as contractual violations.
