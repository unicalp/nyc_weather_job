-- One row = one hour in one borough of New York. All times are in UTC.
create table if not exists weather_hourly (
    time             timestamptz not null,   -- start of the hour
    borough          text        not null,   -- Manhattan, Brooklyn, Queens, Bronx, Staten Island

    -- weather
    temperature_c    double precision,
    feels_like_c     double precision,
    humidity_pct     double precision,
    precipitation_mm double precision,
    wind_speed_kmh   double precision,
    pressure_hpa     double precision,
    cloud_cover_pct  double precision,
    weather_code     integer,                -- WMO code

    -- enrichment
    weather_text     text,                   -- the code as words: Clear sky, Rain ...
    is_wet           boolean,                -- there was rain or snow in this hour
    pm25             double precision,       -- air quality of the same hour and place
    no2              double precision,
    us_aqi           integer,
    aqi_level        text,                   -- Good, Moderate ...

    loaded_at        timestamptz not null default now(),
    primary key (borough, time)
);

-- A hypertable keeps the rows in chunks by time.
-- A query for some days reads only the chunks of these days.
select create_hypertable('weather_hourly', 'time', if_not_exists => true);

-- One row per run of the job. With this table the dashboard can show that the job runs every hour.
create table if not exists job_runs (
    started_at  timestamptz not null default now(),
    runner      text        not null,   -- github or local
    rows_saved  integer     not null,
    newest_hour timestamptz
);
