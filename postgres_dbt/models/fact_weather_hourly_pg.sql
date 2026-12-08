{{
    config(
        materialized='incremental',
        unique_key=['location_id', 'forecast_time']
    )
}}

SELECT
    location_id,
    CAST(forecast_time AS DATE) AS forecast_date,
    forecast_time,
    temperature_c,
    wind_speed_kmh,
    extracted_at_utc
FROM public.raw_weather_hourly

{% if is_incremental() %}
  WHERE forecast_time >= (SELECT MAX(forecast_time) FROM {{ this }})
{% endif %}
