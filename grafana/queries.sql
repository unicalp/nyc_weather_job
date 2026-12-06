create role grafana_reader with login password '<password>';
grant usage on schema public to grafana_reader;
grant select on weather_hourly, job_runs to grafana_reader;