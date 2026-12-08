import os
import requests
import pandas as pd
from datetime import datetime, timezone
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# 1. Load secret DATABASE_URL from .env
load_dotenv()
database_url = os.getenv("DATABASE_URL")

if not database_url:
    raise ValueError("DATABASE_URL not found! Check your .env file.")

# SQLAlchemy requires 'postgresql://' instead of 'postgres://'
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)

CITIES = [
    {"location_id": 1, "city_name": "Guinobatan", "region": "Albay", "lat": 13.19, "lon": 123.60},
    {"location_id": 2, "city_name": "Legazpi", "region": "Albay", "lat": 13.14, "lon": 123.73},
    {"location_id": 3, "city_name": "Manila", "region": "NCR", "lat": 14.60, "lon": 120.98},
]

url = "".join(["https:", "//", "api.", "open-meteo", ".com", "/v1/forecast"])
all_frames = []

# 2. EXTRACT & TRANSFORM
print("1. Extracting live weather for 3 Philippine cities...")
for city in CITIES:
    params = {
        "latitude": city["lat"],
        "longitude": city["lon"],
        "hourly": "temperature_2m,wind_speed_10m"
    }
    response = requests.get(url, params=params)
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

df = pd.concat(all_frames, ignore_index=True)
df = df.dropna(subset=["temperature_c"])
df["extracted_at_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

# 3. LOAD TO CLOUD POSTGRESQL (Idempotent Upsert)
print("2. Connecting to Neon Cloud PostgreSQL...")
engine = create_engine(database_url)

with engine.begin() as conn:
    # Create target table with a composite PRIMARY KEY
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

    # Load into a temporary staging table first
    df.to_sql("stg_weather_hourly", conn, if_exists="replace", index=False)

    # PostgreSQL Upsert: Insert new rows or update existing ones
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
            temperature_c = EXCLUDED.temperature_c,
            wind_speed_kmh = EXCLUDED.wind_speed_kmh,
            extracted_at_utc = EXCLUDED.extracted_at_utc;
    """))

    # Drop temporary staging table and verify count
    conn.execute(text("DROP TABLE IF EXISTS stg_weather_hourly;"))
    total_rows = conn.execute(text("SELECT COUNT(*) FROM raw_weather_hourly;")).scalar()

print(f"SUCCESS! Upserted {len(df)} rows into Cloud PostgreSQL. Total rows in Neon: {total_rows}")
