# Cloud PostgreSQL Weather Data Warehouse & Secrets Pipeline

An end-to-end cloud data engineering pipeline built with Python, SQLAlchemy, Neon Serverless PostgreSQL, and GitHub Actions. Extracts multi-city Philippine weather forecasts and executes idempotent `ON CONFLICT DO UPDATE` upserts into a cloud data warehouse using encrypted environment secrets.

## Architecture
1. **Secrets Management (`.env` & GitHub Secrets):** Keeps database connection strings completely isolated from version control.
2. **Cloud Warehouse Ingestion (`load_postgres.py`):** Pulls live hourly forecasts for Guinobatan, Legazpi, and Manila and performs staging-table PostgreSQL upserts (`ON CONFLICT DO UPDATE`).
3. **Automated Cloud Orchestration (`.github/workflows/daily_postgres_etl.yml`):** Runs daily at 00:00 UTC (8:00 AM PHT) using encrypted repository secrets.
