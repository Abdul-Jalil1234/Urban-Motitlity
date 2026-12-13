# Build progress (resume point if a session is interrupted)

Stack: Python 3 + Flask + SQLite, plain HTML/CSS/JS frontend (Chart.js, Leaflet via CDN).
Data: bundled 100k-row sample in `data/sample/`; full Kaggle `train.csv` goes in `data/raw/`.

- [x] 1. Skeleton, config, schema + indexes
- [x] 2. Cleaning pipeline (`backend/pipeline`), exclusion log, derived features, loader  (tested on sample: 98,785 loaded / 1,215 excluded)
- [x] 3. Custom algorithms (`backend/algorithms`): hash table, min-heap top-K, quickselect, merge sort + tests
- [x] 4. Flask API (`backend/app.py`)
- [x] 5. Frontend dashboard (`frontend/`)
- [x] 6. README, report (`docs/`), video script, DB dump
- [x] 7. Final check against the rubric (fresh-clone run verified: pipeline, 39 tests, API, dashboard)

## Still needed from the team (cannot be automated)
- [ ] Record the 5-minute video (script: `docs/video_script.md`) and paste the link at the top of `README.md`
- [ ] Fill in the team participation sheet (missing sheet = zero) and paste its link in `README.md`
- [ ] Complete the "Team process" box in `docs/report_template.html`, then run `python docs/build_report.py`
- [ ] Run the pipeline on the FULL `train.csv`, then re-run `python docs/build_report.py` so report numbers come from the full data
- [ ] Every member: read the code you will be asked about (algorithms, pipeline, API, frontend)

Run order: `python -m backend.pipeline.run` -> `python -m backend.app`.
