import os
import time
import requests
import pandas as pd
from datetime import datetime, timezone
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from sqlalchemy import create_engine, text

# 1. Load secret DATABASE_URL from .env
load_dotenv()
database_url = os.getenv("DATABASE_URL")
if not database_url:
    raise ValueError("DATABASE_URL not found! Check your .env file.")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)

# 2. Configure Resilient HTTP Session with Exponential Backoff Retries
def get_resilient_session():
    session = requests.Session()
    retry_strategy = Retry(
        total=3,                                  # Retry up to 3 times on failure
        backoff_factor=1,                         # Wait 1s, 2s, 4s between retries
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"]
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session

# Expanded to 6 Philippine cities processed in paginated batches of 2
CITIES = [
    {"location_id": 1, "city_name": "Guinobatan", "region": "Albay", "lat": 13.19, "lon": 123.60},
    {"location_id": 2, "city_name": "Legazpi", "region": "Albay", "lat": 13.14, "lon": 123.73},
    {"location_id": 3, "city_name": "Manila", "region": "NCR", "lat": 14.60, "lon": 120.98},
    {"location_id": 4, "city_name": "Cebu City", "region": "Central Visayas", "lat": 10.31, "lon": 123.89},
    {"location_id": 5, "city_name": "Davao City", "region": "Davao Region", "lat": 7.19, "lon": 125.46},
    {"location_id": 6, "city_name": "Baguio", "region": "CAR", "lat": 16.40, "lon": 120.60},
]

def chunk_list(items, batch_size):
    for i in range(0, len(items), batch_size):
        yield items[i:i + batch_size]

url = "".join(["https:", "//", "api.", "open-meteo", ".com", "/v1/forecast"])
session = get_resilient_session()
all_frames = []

# 3. PAGINATED BATCH EXTRACTION WITH TIMEOUTS
print("1. Extracting live weather in paginated batches of 2 cities...")
for batch_num, city_batch in enumerate(chunk_list(CITIES, batch_size=2), start=1):
    print(f"   -> Fetching Page/Batch {batch_num} ({[c['city_name'] for c in city_batch]})...")
    for city in city_batch:
        params = {
            "latitude": city["lat"],
            "longitude": city["lon"],
            "hourly": "temperature_2m,wind_speed_10m"
        }
        response = session.get(url, params=params, timeout=10)
        response.raise_for_status()
        hourly = response.json()["hourly"]

        df_city = pd.DataFrame({
            "location_id": city["location_id"],
            "city_name": city["city_name"],
            "region": city["region"],
            "latitude": city["lat"],
            "longitude": city["lon"],
            "forecast_time": hourly["time"],
            "temperature_c": hourly["temperature_2m"],
            "wind_speed_kmh": hourly["wind_speed_10m"]
        })
        all_frames.append(df_city)
    time.sleep(0.5)  # Polite rate-limit pause between API batches

df = pd.concat(all_frames, ignore_index=True)
df = df.dropna(subset=["temperature_c"])
df["extracted_at_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

# 4. IDEMPOTENT CLOUD POSTGRESQL UPSERT
print("2. Upserting records into Neon Cloud PostgreSQL...")
engine = create_engine(database_url)

with engine.begin() as conn:
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS raw_weather_hourly (
            location_id INTEGER,
            city_name VARCHAR(50),
            region VARCHAR(50),
            latitude DOUBLE PRECISION,
            longitude DOUBLE PRECISION,
            forecast_time VARCHAR(30),
            temperature_c DOUBLE PRECISION,
            wind_speed_kmh DOUBLE PRECISION,
            extracted_at_utc VARCHAR(30),
            PRIMARY KEY (location_id, forecast_time)
        );
    """))

    df.to_sql("stg_weather_hourly", conn, if_exists="replace", index=False)

    conn.execute(text("""
        INSERT INTO raw_weather_hourly (
            location_id, city_name, region, latitude, longitude,
            forecast_time, temperature_c, wind_speed_kmh, extracted_at_utc
        )
        SELECT
            location_id, city_name, region, latitude, longitude,
            forecast_time, temperature_c, wind_speed_kmh, extracted_at_utc
        FROM stg_weather_hourly
        ON CONFLICT (location_id, forecast_time)
        DO UPDATE SET
            city_name = EXCLUDED.city_name,
            region = EXCLUDED.region,
            temperature_c = EXCLUDED.temperature_c,
            wind_speed_kmh = EXCLUDED.wind_speed_kmh,
            extracted_at_utc = EXCLUDED.extracted_at_utc;
    """))

    conn.execute(text("DROP TABLE IF EXISTS stg_weather_hourly;"))
    total_rows = conn.execute(text("SELECT COUNT(*) FROM raw_weather_hourly;")).scalar()

print(f"SUCCESS! Upserted {len(df)} rows across 6 cities. Total rows in Neon: {total_rows}")
