"""End-to-end pipeline: raw CSV -> cleaned, enriched rows -> SQLite database.

    python -m backend.pipeline.run                       # uses the bundled sample
    python -m backend.pipeline.run --input data/raw/train.csv   # full Kaggle file

The raw file is streamed row by row (constant memory apart from the set of seen
ids), so the full 1.46 M-row train.csv works on an ordinary laptop.
"""
import argparse
import csv
import json
import sqlite3
import time
from collections import OrderedDict
from datetime import datetime

from backend import config
from backend.pipeline import cleaning, features, landmarks

TRIP_COLS = ("source_id", "vendor_id", "pickup_datetime", "dropoff_datetime",
             "passenger_count", "pickup_lat", "pickup_lon", "dropoff_lat",
             "dropoff_lon", "pickup_zone_id", "dropoff_zone_id",
             "store_and_fwd_flag", "duration_s")
FEAT_COLS = ("distance_km", "speed_kmh", "pace_min_per_km", "pickup_month",
             "pickup_dow", "pickup_hour", "time_band", "is_weekend", "is_rush_hour")


def init_db(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    con.execute("PRAGMA synchronous = OFF")
    con.execute("PRAGMA journal_mode = MEMORY")
    con.executescript(config.SCHEMA_SQL.read_text())
    con.execute("PRAGMA foreign_keys = OFF")  # bulk-load order; verified afterwards
    con.executemany("INSERT INTO vendors VALUES (?, ?)",
                    [(1, "Creative Mobile Technologies, LLC"), (2, "VeriFone Inc.")])
    con.executemany("INSERT INTO exclusion_reasons VALUES (?, ?)", cleaning.REASONS.items())
    con.commit()
    return con


def insert_batch(con, batch):
    """Insert trips, then their features (trip_pk is looked up by source id)."""
    cur = con.cursor()
    cur.executemany(
        f"INSERT INTO trips ({','.join(TRIP_COLS)}) VALUES ({','.join('?' * len(TRIP_COLS))})",
        [tuple(r[c] for c in TRIP_COLS) for r in batch])
    first_pk = cur.execute("SELECT MAX(trip_pk) FROM trips").fetchone()[0] - len(batch) + 1
    cur.executemany(
        f"INSERT INTO trip_features (trip_pk,{','.join(FEAT_COLS)}) "
        f"VALUES (?,{','.join('?' * len(FEAT_COLS))})",
        [(first_pk + i, *(r[c] for c in FEAT_COLS)) for i, r in enumerate(batch)])


def run(input_path, db_path=config.DB_PATH):
    started = time.time()
    started_at = datetime.now().isoformat(timespec="seconds")
    con = init_db(db_path)
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    seen = set()
    reason_counts = OrderedDict((code, 0) for code in cleaning.REASONS)
    used_zones = set()
    batch, excluded_rows = [], []
    read = loaded = 0

    with open(input_path, newline="", encoding="utf-8-sig") as fh, \
         open(config.EXCLUDED_LOG, "w", newline="", encoding="utf-8") as log:
        reader = csv.DictReader(fh)
        log_writer = csv.writer(log)
        log_writer.writerow(["source_row", "id", "reason_code", "detail"])
        for line_no, row in enumerate(reader, start=2):  # line 1 is the header
            read += 1
            record, problem = cleaning.clean_row(row, seen)
            if problem:
                code, detail = problem
                reason_counts[code] += 1
                rid = (row.get("id") or "").strip()
                log_writer.writerow([line_no, rid, code, detail])
                excluded_rows.append((line_no, rid or None, code, detail))
                continue
            used_zones.add(record["pickup_zone_id"])
            used_zones.add(record["dropoff_zone_id"])
            batch.append(record)
            if len(batch) >= config.BATCH_SIZE:
                insert_batch(con, batch)
                loaded += len(batch)
                batch = []
                print(f"  ... {read:>9,} rows read, {loaded:>9,} loaded", flush=True)
        if batch:
            insert_batch(con, batch)
            loaded += len(batch)

    # zones: only the grid cells that are actually referenced ---------------
    centers = {zid: features.zone_center(zid) for zid in used_zones}
    labels = landmarks.label_zones(centers)
    zone_rows = []
    for zid in sorted(used_zones):
        lat_bin, lon_bin = divmod(zid, config.ZONE_ID_STRIDE)
        clat, clon = centers[zid]
        zone_rows.append((zid, lat_bin, lon_bin, round(clat, 5), round(clon, 5), labels[zid]))
    con.executemany("INSERT INTO zones VALUES (?,?,?,?,?,?)", zone_rows)
    con.executemany("INSERT INTO excluded_trips (source_row, source_id, reason_code, detail) "
                    "VALUES (?,?,?,?)", excluded_rows)
    excluded = read - loaded
    con.execute("INSERT INTO pipeline_runs (started_at, input_file, rows_read, rows_loaded, "
                "rows_excluded) VALUES (?,?,?,?,?)",
                (started_at, str(input_path), read, loaded, excluded))
    con.commit()

    # integrity check, then indexes -----------------------------------------
    violations = con.execute("PRAGMA foreign_key_check").fetchall()
    if violations:
        raise RuntimeError(f"foreign key violations: {violations[:5]}")
    con.executescript(config.INDEXES_SQL.read_text())
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("ANALYZE")
    con.commit()
    con.close()

    report = {
        "input_file": str(input_path),
        "started_at": started_at,
        "seconds": round(time.time() - started, 1),
        "rows_read": read,
        "rows_loaded": loaded,
        "rows_excluded": excluded,
        "percent_excluded": round(100.0 * excluded / read, 2) if read else 0,
        "excluded_by_reason": {k: v for k, v in reason_counts.items() if v},
        "zones": len(zone_rows),
        "thresholds": {
            "duration_s": [config.MIN_DURATION_S, config.MAX_DURATION_S],
            "passengers": [config.MIN_PASSENGERS, config.MAX_PASSENGERS],
            "min_distance_km": config.MIN_DISTANCE_KM,
            "speed_kmh": [config.MIN_SPEED_KMH, config.MAX_SPEED_KMH],
            "bbox": [config.LAT_MIN, config.LAT_MAX, config.LON_MIN, config.LON_MAX],
        },
    }
    config.CLEANING_REPORT.write_text(json.dumps(report, indent=2))
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default=str(config.DEFAULT_INPUT),
                    help="raw CSV (default: bundled sample)")
    ap.add_argument("--db", default=str(config.DB_PATH), help="output SQLite file")
    args = ap.parse_args()
    from pathlib import Path
    rep = run(Path(args.input), Path(args.db))
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
