# NYC weather job

A small job that loads hourly weather and air quality for the five boroughs of New York into a time-series database. A Grafana dashboard reads from this database.

It belongs to the "Grafana" integration task of my data engineering internship: an external job that periodically gets and exports enriched weather data into a separate time-series database, and a dashboard to analyze the data.

## How it works

```mermaid
flowchart LR
    W["Open-Meteo<br/>weather API"] --> J["weather_job.py<br/>GitHub Actions"]
    A["Open-Meteo<br/>air quality API"] --> J
    P["Power Automate<br/>every hour"] -.starts.-> J
    J --> D["TimescaleDB<br/>on Neon"]
    D --> G["Grafana Cloud<br/>dashboard"]
```

1. `weather_job.py` asks two Open-Meteo APIs for the hourly data of the last 2 days, for one point in each borough. That is 10 calls per run.
2. It puts weather and air quality of the same borough and hour into one row and adds three columns: the weather code as words, a rain flag and the level of the US air quality index. This is the "enriched" part.
3. It saves the rows with an upsert. New hours are inserted, hours that are already in the table are updated. So the job can run again and again, and the next run fills the hours of a missed run.
4. Every run adds one row to the table `job_runs`. The dashboard shows this table, so I can see that the job really runs every hour.

The first run loaded 92 days at once (11,090 rows, from 5 September 2026).

## Files

| File | Job |
|---|---|
| `weather_job.py` | The job |
| `db.py` | Opens the database connection |
| `apply_sql.py` | Runs the files of `sql/` in name order |
| `sql/01_timescaledb.sql` | Turns on the TimescaleDB extension |
| `sql/02_tables.sql` | The tables `weather_hourly` (a hypertable) and `job_runs` |
| `.github/workflows/weather.yml` | The workflow that runs the job |
| `grafana/queries.sql` | The queries of the dashboard panels |
| `grafana/reader_role.sql` | A database user for Grafana that can only read |

## Database

TimescaleDB on Neon (PostgreSQL), in its own project. It has nothing to do with the Fabric lakehouse of my course project.

`weather_hourly` has one row per borough and hour. All times are UTC. It is a hypertable: the rows are kept in chunks by time, and a query for some days reads only the chunks of these days.

## Schedule

The workflow has a cron schedule (minute 17 of every hour). On this new repository GitHub did not start the scheduled runs. So a Power Automate flow starts the workflow every hour through the GitHub API (workflow dispatch). In the Actions list these runs look like manual runs.

## How to run it

1. Create a PostgreSQL database with the TimescaleDB extension.
2. Put the connection string into `secrets.toml` as `DATABASE_URL = "..."`. This file is not in git.
3. `pip install -r requirements.txt`
4. `python apply_sql.py` creates the tables.
5. `python weather_job.py 92` loads the last 92 days. `python weather_job.py` is a normal run (2 days).

On GitHub the connection string is a repository secret with the name `DATABASE_URL`.

## Known limits

- There is one point per borough. It is not an average of the whole borough.
- The air quality model has a grid of about 45 km, so the five boroughs get almost the same PM2.5.
- The values are model data of Open-Meteo, not measurements of a station.
- Neon has only the Apache-2 features of TimescaleDB: hypertables work, compression and continuous aggregates do not.
- The job gets the weather from the API, not from my Fabric project. A job outside of Fabric would need a service principal and a capacity that is always on.

## Data source

Weather data by [Open-Meteo.com](https://open-meteo.com/), licence CC BY 4.0.
