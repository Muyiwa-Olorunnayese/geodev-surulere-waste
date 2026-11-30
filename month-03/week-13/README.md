# Week 13: Batch processing and automation

## What this folder contains
- `paths_demo.py`: Uses `pathlib` to scan directory contents and inspect file stems and extensions.
- `batch_convert.py`: Batch converts LGA facility CSV files to EPSG:32631 GeoPackages with error handling, idempotent skipping and file logging.
- `batch_summary.csv`: Run summary table from `batch_convert.py`.
- `batch_run.log`: Timestamped execution log from `batch_convert.py`.
- `my_batch.py`: Batch converts Surulere waste facility audit CSVs into projected GeoPackages with column validation and exception logging.
- `my_batch_summary.csv`: Run summary table from `my_batch.py` showing successful conversions and one deliberate failure.
- `my_batch_run.log`: Timestamped execution log recording conversion counts and validation errors.

## How to run it
From the repository root:
```bash
uv run month-03/week-13/paths_demo.py
uv run month-03/week-13/batch_convert.py
uv run month-03/week-13/my_batch.py