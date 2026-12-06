import os
import sys
from datetime import datetime, timezone
from time import sleep

import requests

from db import connect

# The five boroughs of New York. The TLC taxi zone table uses the same names.
PLACES = {
    "Manhattan": (40.7831, -73.9712),
    "Brooklyn": (40.6782, -73.9442),
    "Queens": (40.7282, -73.7949),
    "Bronx": (40.8448, -73.8648),
    "Staten Island": (40.5795, -74.1502),
}

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
WEATHER_FIELDS = ("temperature_2m,apparent_temperature,relative_humidity_2m,precipitation,"
                  "wind_speed_10m,surface_pressure,cloud_cover,weather_code")
AIR_FIELDS = "pm2_5,nitrogen_dioxide,us_aqi"

# WMO weather codes as words
WEATHER_TEXT = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Rime fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Dense drizzle",
    56: "Freezing drizzle", 57: "Freezing drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain",
    66: "Freezing rain", 67: "Freezing rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Light showers", 81: "Showers", 82: "Violent showers",
    85: "Snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 97: "Thunderstorm", 99: "Thunderstorm with hail",
}

# US air quality index: the upper limit of every level
AQI_LEVELS = [(50, "Good"), (100, "Moderate"), (150, "Unhealthy for sensitive groups"),
              (200, "Unhealthy"), (300, "Very unhealthy")]

# the columns of weather_hourly in the order of the insert
COLUMNS = ["time", "borough", "temperature_c", "feels_like_c", "humidity_pct", "precipitation_mm",
           "wind_speed_kmh", "pressure_hpa", "cloud_cover_pct", "weather_code",
           "weather_text", "is_wet", "pm25", "no2", "us_aqi", "aqi_level"]


def get_hourly(url, fields, latitude, longitude, past_days):
    # The answer has a "time" list and one list per field. All lists have the same length.
    params = {"latitude": latitude, "longitude": longitude, "hourly": fields,
              "past_days": past_days, "forecast_days": 1, "timezone": "GMT"}
    for attempt in range(3):
        response = requests.get(url, params=params, timeout=60)
        if response.status_code == 200:
            return response.json()["hourly"]
        sleep(20)   # the free API sometimes answers "too many requests": wait and try again
    response.raise_for_status()


def aqi_level(us_aqi):
    if us_aqi is None:
        return None
    for limit, name in AQI_LEVELS:
        if us_aqi <= limit:
            return name
    return "Hazardous"


def build_rows(borough, weather, air, now):
    # Air quality comes from a second API. We find its hour by the time text.
    air_index = {text: i for i, text in enumerate(air["time"])}
    rows = []
    for i, text in enumerate(weather["time"]):
        hour = datetime.fromisoformat(text).replace(tzinfo=timezone.utc)
        if hour > now:
            continue   # the API also gives the forecast for the rest of today; we keep only hours that have started
        j = air_index.get(text)
        code = weather["weather_code"][i]
        rain = weather["precipitation"][i]
        us_aqi = air["us_aqi"][j] if j is not None else None
        rows.append({
            "time": hour,
            "borough": borough,
            "temperature_c": weather["temperature_2m"][i],
            "feels_like_c": weather["apparent_temperature"][i],
            "humidity_pct": weather["relative_humidity_2m"][i],
            "precipitation_mm": rain,
            "wind_speed_kmh": weather["wind_speed_10m"][i],
            "pressure_hpa": weather["surface_pressure"][i],
            "cloud_cover_pct": weather["cloud_cover"][i],
            "weather_code": code,
            # enrichment: words for the code, a rain flag and the air quality of the same hour and place
            "weather_text": WEATHER_TEXT.get(code),
            "is_wet": None if rain is None else rain > 0,
            "pm25": air["pm2_5"][j] if j is not None else None,
            "no2": air["nitrogen_dioxide"][j] if j is not None else None,
            "us_aqi": us_aqi,
            "aqi_level": aqi_level(us_aqi),
        })
    return rows


# 2 past days for a normal run. The first load can take up to 92: python weather_job.py 92
past_days = int(sys.argv[1]) if len(sys.argv) > 1 else 2
now = datetime.now(timezone.utc)

rows = []
for borough, (latitude, longitude) in PLACES.items():
    weather = get_hourly(WEATHER_URL, WEATHER_FIELDS, latitude, longitude, past_days)
    air = get_hourly(AIR_URL, AIR_FIELDS, latitude, longitude, past_days)
    rows += build_rows(borough, weather, air, now)

# New hours are inserted, hours that are already in the table are updated.
# So the job can run again and again, and the next run fills the hours of a missed run.
names = ", ".join(COLUMNS)
values = ", ".join(f"%({name})s" for name in COLUMNS)
updates = ", ".join(f"{name} = excluded.{name}" for name in COLUMNS[2:])
upsert = (f"insert into weather_hourly ({names}) values ({values}) "
          f"on conflict (borough, time) do update set {updates}, loaded_at = now()")

newest_hour = max(row["time"] for row in rows)
runner = "github" if os.environ.get("GITHUB_ACTIONS") else "local"
with connect() as connection:
    connection.cursor().executemany(upsert, rows)
    connection.execute("insert into job_runs (runner, rows_saved, newest_hour) values (%s, %s, %s)",
                       (runner, len(rows), newest_hour))
print(len(rows), "rows saved, newest hour:", newest_hour)
