# Cloud PostgreSQL Weather Warehouse & dbt ELT Pipeline

A production-style cloud data engineering pipeline built with Python, Neon Serverless PostgreSQL, dbt-postgres, and GitHub Actions. Extracts multi-city Philippine weather forecasts using paginated batches and exponential backoff retries, upserts into PostgreSQL, and executes modular dbt SQL models and data quality tests in the cloud.

## Architecture
1. **Resilient Paginated Ingestion (`load_postgres.py`):** Fetches hourly weather forecasts for 6 Philippine cities (Guinobatan, Legazpi, Manila, Cebu City, Davao City, Baguio) in paginated batches with `urllib3` exponential backoff retries, then performs idempotent `ON CONFLICT DO UPDATE` upserts into Neon PostgreSQL.
2. **Cloud SQL Transformations (`postgres_dbt/models/`):** Transforms `public.raw_weather_hourly` directly inside PostgreSQL into `dim_locations_pg` (view), `fact_weather_hourly_pg` (incremental table), and `mart_daily_weather_pg` (materialized analytics table).
3. **Automated Data Quality & CI/CD (`.github/workflows/daily_postgres_etl.yml`):** Enforces `unique` and `not_null` tests via `dbt build` and runs daily at 00:00 UTC (8:00 AM PHT) using encrypted GitHub Secrets.
