# CivicPulse

Data Foundation and Service Analytics

## Client
Aravali Estates Facility Services Private Limited

## Project Objective
Analyze service requests, site performance, SLA compliance and contract-specific penalties.

## Technology Stack
- Python 3.11+
- DuckDB
- Pandas
- Polars
- Streamlit
- Docker

## Run the Pipeline

```bash
python -m src.pipeline
```

## Project Status
Initial setup completed. Day 9 monthly data loading pipeline completed for November 2025.

## Roles Name List
1. Loader - Hirva Kansara
2. Checks - Sri Pujitha Teki
3. Warehouse - Rakhee Singh
4. Measures - Sheba Ainembabazi
5. Dashboard - Rakhee Singh
6. Report - Hirva Kansara

## Day 9 – Monthly Data Loading Pipeline

### Objective
Load one monthly maintenance request CSV file into DuckDB and record the loading results.

### File Processed
AEFS_requests_2025_11.csv

### Loading Results

| Metric | Count |
|---|---:|
| Rows Read | 2321 |
| Rows Loaded | 2193 |
| Rows Set Aside | 128 |

### Database Tables
- requests_day9
- set_aside_day9
- run_log_day9

### Validation
- Verified loaded records in DuckDB.
- Verified records set aside for review.
- Verified run log entry.
- Confirmed row reconciliation: 2193 + 128 = 2321.

### Execution

```bash
python load_data.py
python verify_data.py
```

### Note
Conflicting duplicate request numbers and exact duplicate rows are set aside for review. Other data-quality checks and business-rule validations remain to be completed.