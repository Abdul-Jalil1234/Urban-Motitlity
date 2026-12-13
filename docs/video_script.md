# 5-minute video walkthrough: script and shot list

Target length **4:45-5:00**. Record the screen with the dashboard open at http://127.0.0.1:5000 (full-screen browser),
with the code open in an editor for the architecture part. Every team member should speak: split the sections below
(suggested owner in brackets), because anyone can be asked to explain any part of the project.

| Time | Section | What to show | What to say |
|---|---|---|---|
| 0:00-0:25 | **Hook** [member A] | Dashboard top: title and KPI cards | "This is the Urban Mobility Data Explorer. We took 1.4 million raw NYC taxi trips and built a pipeline, database, API and dashboard to answer one question: how fast does New York really move, when, and where?" |
| 0:25-1:10 | **Architecture** [member B] | `docs/img/architecture.png` | Walk left to right: raw CSV → streaming pipeline (clean, derive features, assign grid zones) → SQLite (3NF) → Flask API with our own algorithms → JS dashboard. Say *why*: Python end-to-end, SQLite for zero-setup reproducibility, vanilla JS, no build step. |
| 1:10-2:00 | **Data cleaning & database** [member C] | Editor: `cleaning.py`, then **Data quality** section of dashboard, then `docs/img/er-diagram.png` | "14 rules, every rejected row logged with a reason: 1.2 % of the sample." Point out zero-distance trips as the biggest category and the surprise that they ran a median 6.5 minutes. Explain the schema: trips / trip_features / zones / vendors, indexes built after bulk load. Mention derived features: distance, speed, time band, rush hour. |
| 2:00-2:50 | **The algorithm** [member D] | Editor: `min_heap.py` `top_k`, `quickselect.py`; then **Watch-list** panel | "We were required to hand-write an algorithm. The dashboard needs the top 10 of 1.4 M trips, so we use a size-K min-heap: O(n log K) time, O(K) space instead of sorting everything. We also wrote a hash table to count trips per zone and quickselect for medians. Each is tested against Python's built-ins." Show the watch-list switching between Fastest / Longest. |
| 2:50-4:10 | **Live demo & insights** [member A/B] | Dashboard, in this order: (1) click "Weekday morning rush" preset, watch KPIs change; (2) rhythm chart and heatmap; (3) map: click a hotspot → filter; toggle drop-offs and corridors; (4) calendar chart: the blizzard dip; (5) vendor/passenger chart; (6) trip table: sort by speed, open a trip's detail. | Tell the three stories: **lunchtime is slower than rush hour**, **Winter Storm Jonas erased ~78 % of a day**, **Vendor 2 records 99.7 % of 5-6 passenger trips: a measurement artefact**. Show at least 3 different filters and one sort. |
| 4:10-4:40 | **Quality & engineering** [member C/D] | Terminal: `python -m pytest -q`; then GitHub repo page | "39 automated tests. All SQL is parameterised; invalid input returns a 400. We tested at 1.5 M rows: the pipeline runs in about 40 s and paging stays under 50 ms after we fixed an index-ordering bug." |
| 4:40-5:00 | **Close** [all] | Dashboard top again | "Future work: official taxi-zone polygons, road-network distances, weather data, PostGIS and deployment. Thanks for watching." |

## Recording checklist

- [ ] Run `python -m backend.pipeline.run` (or on the full `train.csv`) and `python -m backend.app` first; load the page once so the cache is warm.
- [ ] Browser zoom 100-110 %, window at least 1280 px wide; close unrelated tabs and notifications.
- [ ] Rehearse once with a timer. If you run over, cut the Data-quality code walkthrough, not the live demo.
- [ ] Make sure your internet is on if you want street tiles to show on the map.
- [ ] Upload (YouTube *unlisted* or Google Drive with "anyone with the link"), open the link in a private window, then paste it into the top of `README.md`.
