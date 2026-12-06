-- Queries of the Grafana dashboard "NYC weather and air quality".
-- $__timeFilter(...) is a Grafana macro: it becomes the time range that is selected in the dashboard
-- $borough is a dashboard variable: it becomes the list of selected boroughs.


select distinct borough from weather_hourly order by 1;


-- Now (average of the last 3 hours)

select round(avg(temperature_c)::numeric, 1)  as "Temperature, °C",
       round(avg(feels_like_c)::numeric, 1)   as "Feels like, °C",
       round(avg(wind_speed_kmh)::numeric, 1) as "Wind, km/h",
       round(avg(humidity_pct)::numeric)      as "Humidity, %",
       round(avg(pm25)::numeric, 1)           as "PM2.5, µg/m³",
       round(avg(us_aqi)::numeric)            as "US AQI"
from weather_hourly
where borough in ($borough)
  and time > (select max(time) from weather_hourly) - interval '3 hours';


--Temperature by borough
select time, borough as metric, temperature_c
from weather_hourly
where $__timeFilter(time) and borough in ($borough)
order by time;


--Precipitation per day (UTC days)
select time_bucket('1 day', time) as time, borough as metric, sum(precipitation_mm) as precipitation_mm
from weather_hourly
where $__timeFilter(time) and borough in ($borough)
group by 1, 2
order by 1;


--Air quality: PM2.5 and NO2
select time, avg(pm25) as "PM2.5", avg(no2) as "NO2"
from weather_hourly
where $__timeFilter(time) and borough in ($borough)
group by time
order by time;


--Average PM2.5 by wind speed (does wind clean the air?)
select case when wind_speed_kmh < 5 then '0-5'
            when wind_speed_kmh < 10 then '5-10'
            when wind_speed_kmh < 15 then '10-15'
            when wind_speed_kmh < 20 then '15-20'
            else '20+' end          as "Wind, km/h",
       round(avg(pm25)::numeric, 1) as "Average PM2.5"
from weather_hourly
where $__timeFilter(time) and borough in ($borough)
  and wind_speed_kmh is not null and pm25 is not null
group by 1
order by min(wind_speed_kmh);


--Hours by weather type
select weather_text as "Weather", count(*) as "Hours"
from weather_hourly
where $__timeFilter(time) and borough in ($borough) and weather_text is not null
group by 1
order by 2 desc
limit 8;


--Job runs: rows saved by every run
select started_at as time, rows_saved
from job_runs
where $__timeFilter(started_at)
order by 1;


--Last runs job
select started_at as "Started", runner as "Runner", rows_saved as "Rows saved", newest_hour as "Newest hour"
from job_runs
order by started_at desc
limit 10;