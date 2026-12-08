import os
import sys
import subprocess
from urllib.parse import urlparse
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from prefect import flow, task, get_run_logger

@task(name="1. Extract & Load to Neon PostgreSQL", retries=2, retry_delay_seconds=5)
def extract_and_load_task():
    logger = get_run_logger()
    logger.info("Starting paginated API extraction and PostgreSQL upsert...")
    subprocess.run([sys.executable, "load_postgres.py"], check=True)
    logger.info("Extraction and upsert completed.")

@task(name="2. Run dbt Cloud Models & Quality Tests", retries=1, retry_delay_seconds=5)
def dbt_transform_task():
    logger = get_run_logger()
    load_dotenv()
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise ValueError("DATABASE_URL is missing from environment variables.")
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql://", 1)

    u = urlparse(db_url)
    env = os.environ.copy()
    env.update({
        "PGHOST": u.hostname,
        "PGUSER": u.username,
        "PGPASSWORD": u.password,
        "PGDATABASE": u.path.lstrip("/")
    })

    logger.info("Executing dbt build inside Neon PostgreSQL...")
    subprocess.run(["dbt", "build", "--profiles-dir", "."], cwd="postgres_dbt", env=env, check=True)
    logger.info("All dbt models and tests passed.")

@task(name="3. Verify Cloud Mart Row Count")
def verify_warehouse_task():
    logger = get_run_logger()
    load_dotenv()
    db_url = os.getenv("DATABASE_URL")
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql://", 1)

    engine = create_engine(db_url)
    with engine.connect() as conn:
        mart_rows = conn.execute(text("SELECT COUNT(*) FROM public.mart_daily_weather_pg;")).scalar()
        cities = conn.execute(text("SELECT COUNT(DISTINCT city_name) FROM public.mart_daily_weather_pg;")).scalar()
    logger.info(f"Warehouse verified: {mart_rows} daily summary rows across {cities} Philippine cities.")

@flow(name="Philippine Weather Cloud ELT Flow", log_prints=True)
def weather_cloud_elt_flow():
    extract_and_load_task()
    dbt_transform_task()
    verify_warehouse_task()

if __name__ == "__main__":
    weather_cloud_elt_flow()
