import os
import streamlit as st
import pandas as pd
import plotly.express as px
from dotenv import load_dotenv
from sqlalchemy import create_engine

st.set_page_config(page_title="Philippine Cloud Weather Warehouse BI", layout="wide")

load_dotenv()
database_url = os.getenv("DATABASE_URL")
if not database_url and "DATABASE_URL" in st.secrets:
    database_url = st.secrets["DATABASE_URL"]

if not database_url:
    st.error("DATABASE_URL not configured. Add it to .env locally or Streamlit Secrets in the cloud.")
    st.stop()

if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)

st.title("Philippine Cloud Weather Warehouse Dashboard")
st.markdown("Powered by **Python**, **Prefect**, **Neon Serverless PostgreSQL**, **dbt-postgres**, and **Streamlit**")

@st.cache_data(ttl=600)
def load_mart_data(db_uri):
    engine = create_engine(db_uri)
    query = """
        SELECT city_name, region, forecast_date, min_temp_c, max_temp_c, avg_temp_c, max_wind_kmh
        FROM public.mart_daily_weather_pg
        ORDER BY forecast_date ASC, city_name ASC;
    """
    return pd.read_sql(query, engine)

if st.sidebar.button("Refresh from Neon Cloud"):
    st.cache_data.clear()

df_daily = load_mart_data(database_url)

regions = sorted(df_daily["region"].unique().tolist())
selected_regions = st.sidebar.multiselect("Filter by Region", regions, default=regions)
df_region = df_daily[df_daily["region"].isin(selected_regions)]

cities = sorted(df_region["city_name"].unique().tolist())
selected_cities = st.sidebar.multiselect("Select Cities to Compare", cities, default=cities)
filtered_df = df_region[df_region["city_name"].isin(selected_cities)]

col1, col2, col3, col4 = st.columns(4)
col1.metric("Cities Tracked", len(filtered_df["city_name"].unique()))
col2.metric("Hottest Forecast", f"{filtered_df['max_temp_c'].max()} \u00b0C")
col3.metric("Coolest Forecast", f"{filtered_df['min_temp_c'].min()} \u00b0C")
col4.metric("Peak Wind Speed", f"{filtered_df['max_wind_kmh'].max()} km/h")

st.subheader("7-Day Average Temperature Across Philippine Cities")
fig = px.line(
    filtered_df,
    x="forecast_date",
    y="avg_temp_c",
    color="city_name",
    markers=True,
    labels={"forecast_date": "Date", "avg_temp_c": "Avg Temp (\u00b0C)", "city_name": "City"}
)
st.plotly_chart(fig, width="stretch")

st.subheader("Live Neon PostgreSQL Mart Table (public.mart_daily_weather_pg)")
st.dataframe(filtered_df, width="stretch")
