# Build progress (resume point if a session is interrupted)

Stack: Python 3 + Flask + SQLite, plain HTML/CSS/JS frontend (Chart.js, Leaflet via CDN).
Data: bundled 100k-row sample in `data/sample/`; full Kaggle `train.csv` goes in `data/raw/`.

- [x] 1. Skeleton, config, schema + indexes
- [x] 2. Cleaning pipeline (`backend/pipeline`), exclusion log, derived features, loader  (tested on sample: 98,785 loaded / 1,215 excluded)
- [x] 3. Custom algorithms (`backend/algorithms`): hash table, min-heap top-K, quickselect, merge sort + tests
- [x] 4. Flask API (`backend/app.py`)
- [x] 5. Frontend dashboard (`frontend/`)
- [ ] 6. README, report (`docs/`), video script, DB dump
- [ ] 7. Final check against the rubric

Run order: `python -m backend.pipeline.run` -> `python -m backend.app`.
