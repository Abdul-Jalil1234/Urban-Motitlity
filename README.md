# Urban Mobility Data Explorer

An end-to-end full-stack application that turns the raw **NYC Taxi Trip Duration** data (Kaggle, 2016) into an
interactive story about how New York moves: a cleaning pipeline, a normalised relational database, a REST API,
and a browser dashboard.

> **Video walkthrough (5 min):** `ADD LINK HERE` &nbsp;·&nbsp; **Technical report:** [`docs/Technical_Report.pdf`](docs/Technical_Report.pdf)
> &nbsp;·&nbsp; **Team participation sheet:** `ADD LINK HERE`

![Dashboard](docs/img/dashboard-top.png)

## What it does

| Layer | What we built |
|---|---|
| **Data processing** | Streaming pipeline (`backend/pipeline/`) with 14 validation rules, an auditable exclusion log, and 6 derived features (haversine distance, speed, pace, time band, rush-hour and weekend flags). |
| **Database** | Normalised (3NF) SQLite schema: `vendors`, `zones`, `trips`, `trip_features`, `excluded_trips`, `exclusion_reasons`, `pipeline_runs`, with foreign keys, CHECK constraints and indexes matched to the dashboard filters. |
| **Backend** | Flask JSON API with parameterised filters, input validation, caching, and analytics powered by **hand-written algorithms** (hash table, min-heap top-K, quickselect, merge sort). |
| **Frontend** | Responsive HTML/CSS/JS dashboard: filters and quick views, KPIs, hourly chart, weekday×hour heatmap, hotspot map, daily trend, distributions, vendor/passenger charts, anomaly watch-list, sortable trip table with detail view, and a data-quality panel. |

## Quick start (about 2 minutes)

Requirements: **Python 3.10+** (tested on 3.13). No database server needed: SQLite ships with Python.

```bash
git clone https://github.com/Abdul-Jalil1234/Urban-Motitlity.git
cd Urban-Motitlity

# 1. create an isolated environment and install dependencies
python3 -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. clean the data and build the database (uses the bundled 100,000-row sample)
python -m backend.pipeline.run

# 3. start the backend + dashboard
python -m backend.app
```

Open **http://127.0.0.1:5000** in your browser. That's it: the Flask server serves both the API and the dashboard.
(On Windows use `python` instead of `python3` if needed.)

### Using the full Kaggle dataset

1. Download `train.zip` from the [Kaggle competition page](https://www.kaggle.com/competitions/nyc-taxi-trip-duration/data?select=train.zip) and unzip it.
2. Put `train.csv` in `data/raw/` (that folder is git-ignored).
3. Rebuild the database from the full file (about 40 seconds, ~300 MB of RAM for 1.46 M rows):

   ```bash
   python -m backend.pipeline.run --input data/raw/train.csv
   python -m backend.app
   ```

The first request for each filter combination can take 1-3 s on the full data; the server pre-warms the default view at start-up and
caches every result, so repeat requests are instant.

### Run the tests

```bash
python -m pytest -q          # 39 tests: cleaning rules, algorithms vs. the standard library, API, validation
```

### Regenerate the PDF report with *your* numbers (optional)

The report in `docs/` is generated from the live database, so after loading the full dataset you can refresh every figure and chart:

```bash
pip install playwright && playwright install chromium
python docs/build_report.py            # writes docs/Technical_Report.pdf
```

## Project structure

```
backend/
  config.py              all paths and cleaning thresholds in one place
  pipeline/
    cleaning.py          14 validation rules -> clean record or (reason, detail)
    features.py          haversine distance, speed, time band, rush hour, grid zones
    landmarks.py         labels grid cells with the nearest landmark (JFK, Times Square, ...)
    run.py               CSV -> clean -> enrich -> SQLite, plus exclusion log and report
  algorithms/            written from scratch (no heapq / Counter / sorted)
    hash_counter.py      open-addressing hash table
    min_heap.py          binary min-heap + streaming top-K
    quickselect.py       k-th smallest / percentiles in O(n)
    merge_sort.py        stable merge sort
  db.py                  read-only connection + safe, parameterised filter builder
  app.py                 Flask API and static file server
database/
  schema.sql             tables, keys, constraints
  indexes.sql            indexes (created after bulk load)
  urban_mobility_sample_dump.sql.gz   full SQL dump of the sample database
frontend/                index.html, css/, js/ (ES modules), vendor/ (Chart.js, Leaflet, bundled)
data/sample/             100,000-row sample of train.csv so the project runs out of the box
docs/                    report template + build script, PDF report, diagrams, video script
tests/                   pytest suite
```

## Database design

![ER diagram](docs/img/er-diagram.png)

* `trips` stores raw facts, `trip_features` stores values *we computed* (1:1), so formulas can change without touching source data.
* `zones` is a ~1 km grid dimension, so trips point at two zone ids instead of repeating location data, and hotspot queries are cheap.
* `excluded_trips` + `exclusion_reasons` make every rejected row auditable.
* Indexes: pickup time, pickup/drop-off zone, vendor, passengers, duration, (weekday, hour), distance, speed, time band, month.
* Load the schema yourself with `database/schema.sql` + `database/indexes.sql`, or restore the sample with
  `gunzip -c database/urban_mobility_sample_dump.sql.gz | sqlite3 data/processed/urban_mobility.db`.

## API reference

All endpoints accept the same filters as query-string parameters: `date_from`, `date_to` (YYYY-MM-DD), `hour_from`, `hour_to`,
`dow` (0=Mon..6=Sun, comma list), `time_band`, `min_distance`/`max_distance` (km), `min_duration`/`max_duration` (minutes),
`min_speed`/`max_speed` (km/h), `passengers` (comma list), `vendor`, `pickup_zone`, `dropoff_zone`, `rush` (0/1), `weekend` (0/1).
Invalid input returns HTTP 400 with a JSON error message.

| Endpoint | Returns |
|---|---|
| `GET /api/meta` | date range, vendors, named zones for the filter menus |
| `GET /api/summary` | trips, average distance/speed, **median and p90 duration** (quickselect) |
| `GET /api/hourly` | trips and median speed/duration per hour |
| `GET /api/heatmap` | trips and speed per weekday × hour |
| `GET /api/daily` | trips per day |
| `GET /api/histogram?metric=distance\|duration\|speed` | distribution bins |
| `GET /api/categories` | vendor, passenger and time-band breakdowns |
| `GET /api/hotspots?kind=pickup\|dropoff&k=10` | top-K busiest zones (**hash counter + min-heap**) |
| `GET /api/corridors?k=10` | top-K origin→destination zone pairs |
| `GET /api/extremes?metric=speed\|slowest\|distance\|duration&k=10` | anomaly watch-list (min-heap, single pass) |
| `GET /api/trips?sort=&order=&page=&page_size=` | paginated, sortable trip table |
| `GET /api/trips/<id>` | one trip with all derived fields |
| `GET /api/quality` | cleaning report and sample of excluded rows |

## Data cleaning rules (summary)

Every rejected row is written to `data/processed/excluded_records.csv` and the `excluded_trips` table with a reason code.

| Rule | Threshold |
|---|---|
| Missing field / bad timestamp / bad number / bad flag | row malformed |
| Duplicate id | same `id` seen before |
| Dropoff not after pickup; duration mismatch | reported duration must equal dropoff − pickup (±1 s) |
| Duration out of range | 30 s to 3 h |
| Passenger count | 1 to 6 |
| Coordinates outside NYC | lat 40.45–40.95, lon −74.30–−73.65 |
| Zero distance | straight-line distance < 50 m |
| Impossible / implausibly slow speed | > 100 km/h or < 1 km/h |

Thresholds live in `backend/config.py`. Note: the Kaggle file has **no fare, tip or distance columns**, so distance is derived from
coordinates (haversine) and no fare analysis is attempted.

## Troubleshooting

* **"database not found / 503"**: run `python -m backend.pipeline.run` before starting the server.
* **Map shows circles but no street tiles**: the tiles load from the internet (OpenStreetMap, no API key needed); everything else works offline.
* **Port 5000 busy** (common on macOS): run `PORT=5001 python -m backend.app` and open http://127.0.0.1:5001.
* **`python: command not found`**: use `python3`, or `py` on Windows.

## Credits

Data: NYC Taxi & Limousine Commission trip records via the Kaggle *NYC Taxi Trip Duration* competition.
Libraries: Flask, Chart.js (MIT), Leaflet (BSD-2). Map tiles © OpenStreetMap contributors.
