# Cloud PostgreSQL Weather Warehouse & ELT Pipeline

**[View Live Cloud Dashboard](https://weather-app-warehouse-dmzz9js8sjpfmhukp7fmcn.streamlit.app/)**

End-to-end cloud data engineering pipeline covering resilient API ingestion, Neon Serverless PostgreSQL, `dbt-postgres`, Prefect orchestration, Docker, and an S3-compatible Parquet archive.

## Architecture
1. **Resilient API Ingestion (`load_postgres.py`):** Fetches 7-day hourly forecasts for 6 Philippine cities (Baguio, Cebu City, Davao City, Guinobatan, Legazpi, Manila) in batches of 2 with `urllib3` exponential backoff retries, then runs staging-table `ON CONFLICT DO UPDATE` upserts into `public.raw_weather_hourly` (1,008 rows).
2. **Cloud SQL Modeling (`postgres_dbt/`):** Builds `dim_locations_pg` (view), `fact_weather_hourly_pg` (incremental), and `mart_daily_weather_pg` (table, 42 rows) directly in Neon PostgreSQL with 6 `unique` / `not_null` tests.
3. **Prefect Orchestration (`flow.py`):** Wraps ingestion, `dbt build`, and mart row verification in `@flow` and `@task` retries.
4. **CI/CD (`.github/workflows/daily_postgres_etl.yml`):** Runs `python flow.py` daily at `00:00 UTC` (`08:00 PHT`) using encrypted `DATABASE_URL` GitHub Secrets.
5. **Docker (`Dockerfile`, `.dockerignore`):** Packages `flow.py` and `postgres_dbt/` into `python:3.11-slim` with runtime secrets via `--env-file .env`.
6. **S3 Parquet Archive & IAM (`archive_to_s3.py`, `iam/weather_lake_raw_write.json`):** Writes date-partitioned Parquet snapshots (`raw/weather/dt=YYYY-MM-DD/run_HHMMSSZ.parquet`) via `boto3` (tested locally against RustFS) alongside a `raw/*`-scoped IAM policy blueprint. Local S3 emulators do not enforce IAM.
7. **Cloud BI (`dashboard_pg.py`):** Queries `public.mart_daily_weather_pg` over SSL with Region and City filters.

## Run Locally
```bash
pip install -r requirements.txt
python flow.py
streamlit run dashboard_pg.py
```

## Run in Docker
```bash
docker build -t weather-elt-pipeline .
docker run --rm --env-file .env weather-elt-pipeline
```

## Archive Raw Parquet (S3-Compatible)
```bash
python archive_to_s3.py
```
