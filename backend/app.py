"""Flask API + static file server for the dashboard.

    python -m backend.app            # http://127.0.0.1:5000
"""
import os
import threading
from datetime import datetime

from flask import Flask, jsonify, request, send_from_directory

from backend import config
from backend.algorithms import HashCounter, merge_sort, percentile, top_k
from backend.db import FROM, FilterError, build_where, connect

app = Flask(__name__, static_folder=None)
FRONTEND = config.ROOT / "frontend"
_local = threading.local()      # one SQLite connection per thread
_cache = {}
_CACHE_MAX = 300

DOW_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def db():
    if getattr(_local, "con", None) is None:
        _local.con = connect()
    return _local.con


def cached(fn):
    """Memoise a GET endpoint per query string (the database is read-only)."""
    def wrapper(*a, **kw):
        key = (request.path, tuple(sorted(request.args.items())))
        if key not in _cache:
            if len(_cache) >= _CACHE_MAX:
                _cache.clear()
            _cache[key] = fn(*a, **kw)
        return jsonify(_cache[key])
    wrapper.__name__ = fn.__name__
    return wrapper


@app.errorhandler(FilterError)
def bad_filter(err):
    return jsonify(error=str(err)), 400


@app.errorhandler(FileNotFoundError)
def no_db(err):
    return jsonify(error=str(err)), 503


def rows(sql, params=()):
    return db().execute(sql, params).fetchall()


def zone_labels():
    return {r["zone_id"]: dict(r) for r in rows("SELECT * FROM zones")}


def zone_name(z):
    return z["landmark"] or f"Grid {z['lat_bin']}-{z['lon_bin']}"


def _int_arg(name, default, lo, hi):
    try:
        v = int(request.args.get(name, default))
    except ValueError:
        raise FilterError(f"'{name}' must be an integer")
    return max(lo, min(hi, v))


# --------------------------------------------------------------------------
# metadata and summaries
# --------------------------------------------------------------------------
@app.get("/api/meta")
@cached
def meta():
    r = rows(f"SELECT MIN(t.pickup_datetime) lo, MAX(t.pickup_datetime) hi, "
             f"MAX(f.distance_km) dmax, MAX(f.speed_kmh) smax, MAX(t.duration_s) tmax {FROM}")[0]
    zones = rows("SELECT z.zone_id, z.landmark, COUNT(*) n FROM zones z "
                 "JOIN trips t ON t.pickup_zone_id = z.zone_id "
                 "WHERE z.landmark IS NOT NULL GROUP BY z.zone_id ORDER BY n DESC")
    return {
        "date_min": r["lo"][:10], "date_max": r["hi"][:10],
        "distance_max": round(r["dmax"], 1), "speed_max": round(r["smax"], 1),
        "duration_max_min": round(r["tmax"] / 60, 1),
        "vendors": [dict(v) for v in rows("SELECT * FROM vendors")],
        "landmark_zones": [{"zone_id": z["zone_id"], "name": z["landmark"], "trips": z["n"]}
                           for z in zones],
        "dow_names": DOW_NAMES,
    }


@app.get("/api/summary")
@cached
def summary():
    where, p = build_where(request.args)
    r = rows(f"SELECT COUNT(*) n, AVG(f.distance_km) d, AVG(f.speed_kmh) s, "
             f"AVG(t.duration_s) dur, SUM(f.is_rush_hour) rush, "
             f"SUM(t.passenger_count) pax {FROM}{where}", p)[0]
    n = r["n"]
    durations = [x[0] for x in db().execute(f"SELECT t.duration_s {FROM}{where}", p)]
    return {
        "trips": n,
        "avg_distance_km": round(r["d"] or 0, 2),
        "avg_speed_kmh": round(r["s"] or 0, 1),
        "avg_duration_min": round((r["dur"] or 0) / 60, 1),
        # median / p90 via the hand-written quickselect, not SQL
        "median_duration_min": round((percentile(durations, 50) or 0) / 60, 1),
        "p90_duration_min": round((percentile(durations, 90) or 0) / 60, 1),
        "rush_share": round((r["rush"] or 0) / n, 3) if n else 0,
        "passengers": r["pax"] or 0,
    }


@app.get("/api/hourly")
@cached
def hourly():
    """Trips per hour plus median/p90 duration and median speed (quickselect)."""
    where, p = build_where(request.args)
    buckets_dur = [[] for _ in range(24)]
    buckets_speed = [[] for _ in range(24)]
    for h, dur, sp in db().execute(
            f"SELECT f.pickup_hour, t.duration_s, f.speed_kmh {FROM}{where}", p):
        buckets_dur[h].append(dur)
        buckets_speed[h].append(sp)
    out = []
    for h in range(24):
        n = len(buckets_dur[h])
        out.append({
            "hour": h, "trips": n,
            "median_duration_min": round(percentile(buckets_dur[h], 50) / 60, 2) if n else None,
            "p90_duration_min": round(percentile(buckets_dur[h], 90) / 60, 2) if n else None,
            "median_speed_kmh": round(percentile(buckets_speed[h], 50), 2) if n else None,
        })
    return out


@app.get("/api/heatmap")
@cached
def heatmap():
    where, p = build_where(request.args)
    cells = rows(f"SELECT f.pickup_dow dow, f.pickup_hour hr, COUNT(*) n, AVG(f.speed_kmh) sp "
                 f"{FROM}{where} GROUP BY dow, hr", p)
    return {"days": DOW_NAMES,
            "cells": [{"dow": c["dow"], "hour": c["hr"], "trips": c["n"],
                       "avg_speed": round(c["sp"], 2)} for c in cells]}


@app.get("/api/daily")
@cached
def daily():
    where, p = build_where(request.args)
    data = rows(f"SELECT substr(t.pickup_datetime,1,10) d, COUNT(*) n, AVG(f.speed_kmh) sp "
                f"{FROM}{where} GROUP BY d ORDER BY d", p)
    return [{"date": r["d"], "trips": r["n"], "avg_speed": round(r["sp"], 2)} for r in data]


HIST = {  # metric -> (SQL expression, bin width, max value shown, label)
    "distance": ("f.distance_km", 1.0, 20, "km"),
    "duration": ("t.duration_s / 60.0", 2.5, 60, "min"),
    "speed": ("f.speed_kmh", 2.0, 60, "km/h"),
}


@app.get("/api/histogram")
@cached
def histogram():
    metric = request.args.get("metric", "distance")
    if metric not in HIST:
        raise FilterError("metric must be distance, duration or speed")
    expr, width, vmax, unit = HIST[metric]
    where, p = build_where(request.args)
    data = rows(f"SELECT CAST(({expr}) / {width} AS INTEGER) b, COUNT(*) n {FROM}{where} "
                f"GROUP BY b", p)
    nbins = int(vmax / width)
    counts = [0] * (nbins + 1)                      # last bin = overflow ("vmax+")
    for r in data:
        counts[min(r["b"], nbins)] += r["n"]
    labels = [f"{i * width:g}-{(i + 1) * width:g}" for i in range(nbins)] + [f"{vmax}+"]
    return {"metric": metric, "unit": unit, "labels": labels, "counts": counts}


@app.get("/api/categories")
@cached
def categories():
    where, p = build_where(request.args)
    vendors = rows(f"SELECT v.vendor_id vid, v.vendor_name name, COUNT(*) n, AVG(f.speed_kmh) sp, "
                   f"AVG(t.passenger_count) pax, SUM(t.store_and_fwd_flag = 'Y') sf {FROM} "
                   f"JOIN vendors v ON v.vendor_id = t.vendor_id{where} GROUP BY v.vendor_id", p)
    pax = rows(f"SELECT t.vendor_id vid, t.passenger_count c, COUNT(*) n {FROM}{where} "
               f"GROUP BY t.vendor_id, c ORDER BY c", p)
    bands = rows(f"SELECT f.time_band b, COUNT(*) n, AVG(f.speed_kmh) sp {FROM}{where} "
                 f"GROUP BY b", p)
    order = {"Night": 0, "Morning": 1, "Midday": 2, "Afternoon": 3, "Evening": 4}
    return {
        "vendors": [{"vendor_id": r["vid"], "name": r["name"], "trips": r["n"],
                     "avg_speed": round(r["sp"], 2), "avg_passengers": round(r["pax"], 2),
                     "store_and_fwd": r["sf"]} for r in vendors],
        "passengers_by_vendor": [{"vendor_id": r["vid"], "count": r["c"], "trips": r["n"]} for r in pax],
        "time_bands": merge_sort(
            [{"band": r["b"], "trips": r["n"], "avg_speed": round(r["sp"], 2)} for r in bands],
            key=lambda x: order[x["band"]]),
    }


# --------------------------------------------------------------------------
# analytics that use the hand-written algorithms
# --------------------------------------------------------------------------
@app.get("/api/hotspots")
@cached
def hotspots():
    """Top-K busiest zones: HashCounter (count) -> MinHeap top-K (rank).

    O(n) to count + O(m log K) to rank m zones, vs O(n log n) for sort-all.
    """
    kind = request.args.get("kind", "pickup")
    if kind not in ("pickup", "dropoff"):
        raise FilterError("kind must be pickup or dropoff")
    k = _int_arg("k", 10, 1, 500)
    where, p = build_where(request.args)
    col = "t.pickup_zone_id" if kind == "pickup" else "t.dropoff_zone_id"

    counter = HashCounter()
    for (zid,) in db().execute(f"SELECT {col} {FROM}{where}", p):
        counter.increment(zid)
    total = sum(c for _, c in counter.items())

    zones = zone_labels()
    ranked = top_k(counter.items(), k, score=lambda kv: kv[1])
    return {
        "kind": kind, "total_trips": total, "zones_seen": len(counter),
        "hotspots": [{
            "rank": i + 1, "zone_id": zid, "name": zone_name(zones[zid]),
            "landmark": zones[zid]["landmark"],
            "lat": zones[zid]["center_lat"], "lon": zones[zid]["center_lon"],
            "trips": cnt, "share": round(cnt / total, 4),
        } for i, (cnt, (zid, _)) in enumerate(ranked)],
    }


@app.get("/api/corridors")
@cached
def corridors():
    """Top-K origin->destination zone pairs (same HashCounter + heap pipeline)."""
    k = _int_arg("k", 10, 1, 100)
    where, p = build_where(request.args)
    counter = HashCounter()
    for pz, dz in db().execute(
            f"SELECT t.pickup_zone_id, t.dropoff_zone_id {FROM}{where}", p):
        if pz != dz:
            counter.increment(pz * 100000 + dz)
    zones = zone_labels()
    ranked = top_k(counter.items(), k, score=lambda kv: kv[1])
    out = []
    for i, (cnt, (key, _)) in enumerate(ranked):
        pz, dz = divmod(key, 100000)
        out.append({"rank": i + 1, "from": zone_name(zones[pz]), "to": zone_name(zones[dz]),
                    "from_lat": zones[pz]["center_lat"], "from_lon": zones[pz]["center_lon"],
                    "to_lat": zones[dz]["center_lat"], "to_lon": zones[dz]["center_lon"],
                    "trips": cnt})
    return out


EXTREME_METRICS = {
    "speed": "f.speed_kmh", "distance": "f.distance_km", "duration": "t.duration_s",
    "slowest": "f.pace_min_per_km",
}


@app.get("/api/extremes")
@cached
def extremes():
    """Anomaly watch-list: K most extreme trips, found in one streaming pass."""
    metric = request.args.get("metric", "speed")
    if metric not in EXTREME_METRICS:
        raise FilterError(f"metric must be one of {', '.join(EXTREME_METRICS)}")
    k = _int_arg("k", 10, 1, 100)
    where, p = build_where(request.args)
    cur = db().execute(
        f"SELECT t.source_id, t.pickup_datetime, t.duration_s, f.distance_km, f.speed_kmh, "
        f"t.passenger_count, {EXTREME_METRICS[metric]} AS score {FROM}{where}", p)
    ranked = top_k(cur, k, score=lambda r: r["score"])
    return [{"rank": i + 1, "id": r["source_id"], "pickup": r["pickup_datetime"],
             "duration_min": round(r["duration_s"] / 60, 1), "distance_km": r["distance_km"],
             "speed_kmh": r["speed_kmh"], "passengers": r["passenger_count"]}
            for i, (_, r) in enumerate(ranked)]


# --------------------------------------------------------------------------
# trip explorer (table + detail)
# --------------------------------------------------------------------------
# sort key -> (column, tie-breaker). The tie-breaker lives on the SAME table and
# runs in the SAME direction as the sort column, so SQLite can walk the index
# instead of sorting millions of rows (measured: 2.3 s -> 0.03 s on 1.5 M trips).
SORT_COLUMNS = {
    "pickup_datetime": ("t.pickup_datetime", "t.trip_pk"), "duration": ("t.duration_s", "t.trip_pk"),
    "distance": ("f.distance_km", "f.trip_pk"), "speed": ("f.speed_kmh", "f.trip_pk"),
    "passengers": ("t.passenger_count", "t.trip_pk"),
}


@app.get("/api/trips")
@cached
def trips():
    sort = request.args.get("sort", "pickup_datetime")
    if sort not in SORT_COLUMNS:
        raise FilterError(f"sort must be one of {', '.join(SORT_COLUMNS)}")
    order = "ASC" if request.args.get("order", "desc").lower() == "asc" else "DESC"
    page = _int_arg("page", 1, 1, 10_000_000)
    size = _int_arg("page_size", 25, 1, 100)
    where, p = build_where(request.args)

    key = ("trips-count", where, tuple(p))
    if key not in _cache:
        _cache[key] = db().execute(f"SELECT COUNT(*) {FROM}{where}", p).fetchone()[0]
    total = _cache[key]

    data = rows(
        f"SELECT t.source_id, t.pickup_datetime, t.dropoff_datetime, t.duration_s, "
        f"t.passenger_count, t.vendor_id, f.distance_km, f.speed_kmh, f.time_band, "
        f"pz.landmark pl, dz.landmark dl, t.pickup_zone_id, t.dropoff_zone_id "
        f"{FROM} JOIN zones pz ON pz.zone_id = t.pickup_zone_id "
        f"JOIN zones dz ON dz.zone_id = t.dropoff_zone_id{where} "
        f"ORDER BY {SORT_COLUMNS[sort][0]} {order}, {SORT_COLUMNS[sort][1]} {order} LIMIT ? OFFSET ?",
        p + [size, (page - 1) * size])
    return {
        "total": total, "page": page, "page_size": size,
        "pages": max(1, -(-total // size)),
        "trips": [{
            "id": r["source_id"], "pickup": r["pickup_datetime"], "dropoff": r["dropoff_datetime"],
            "duration_min": round(r["duration_s"] / 60, 1), "distance_km": r["distance_km"],
            "speed_kmh": r["speed_kmh"], "passengers": r["passenger_count"],
            "vendor": r["vendor_id"], "time_band": r["time_band"],
            "pickup_area": r["pl"] or f"zone {r['pickup_zone_id']}",
            "dropoff_area": r["dl"] or f"zone {r['dropoff_zone_id']}",
        } for r in data]}


@app.get("/api/trips/<trip_id>")
def trip_detail(trip_id):
    r = rows(f"SELECT t.*, f.*, v.vendor_name, pz.landmark pl, dz.landmark dl {FROM} "
             f"JOIN vendors v ON v.vendor_id = t.vendor_id "
             f"JOIN zones pz ON pz.zone_id = t.pickup_zone_id "
             f"JOIN zones dz ON dz.zone_id = t.dropoff_zone_id WHERE t.source_id = ?", (trip_id,))
    if not r:
        return jsonify(error="trip not found"), 404
    d = dict(r[0])
    d["pickup_dow_name"] = DOW_NAMES[d["pickup_dow"]]
    return jsonify(d)


# --------------------------------------------------------------------------
# data quality
# --------------------------------------------------------------------------
@app.get("/api/quality")
@cached
def quality():
    run = rows("SELECT * FROM pipeline_runs ORDER BY run_id DESC LIMIT 1")[0]
    reasons = rows("SELECT r.reason_code code, r.description, COUNT(e.exclusion_id) n "
                   "FROM exclusion_reasons r JOIN excluded_trips e USING(reason_code) "
                   "GROUP BY r.reason_code ORDER BY n DESC")
    samples = rows("SELECT source_row, source_id, reason_code, detail FROM excluded_trips "
                   "ORDER BY exclusion_id LIMIT 12")
    return {
        "rows_read": run["rows_read"], "rows_loaded": run["rows_loaded"],
        "rows_excluded": run["rows_excluded"], "input_file": run["input_file"].split("/")[-1],
        "reasons": [{"code": r["code"], "description": r["description"], "count": r["n"]} for r in reasons],
        "samples": [dict(s) for s in samples],
    }


@app.get("/api/health")
def health():
    return jsonify(status="ok", time=datetime.now().isoformat(timespec="seconds"))


# --------------------------------------------------------------------------
# frontend
# --------------------------------------------------------------------------
@app.get("/")
def index():
    return send_from_directory(FRONTEND, "index.html")


@app.get("/<path:path>")
def static_files(path):
    return send_from_directory(FRONTEND, path)


WARM_URLS = ["/api/meta", "/api/summary", "/api/hourly", "/api/heatmap", "/api/daily",
             "/api/histogram?metric=distance", "/api/categories", "/api/hotspots?kind=pickup&k=150",
             "/api/corridors?k=10", "/api/extremes?metric=speed&k=10", "/api/quality",
             "/api/trips?sort=pickup_datetime&order=desc&page=1&page_size=25"]


def warm_cache():
    """Pre-compute the unfiltered dashboard in the background so the first page
    load is instant even on the full 1.4 M-row dataset."""
    def work():
        client = app.test_client()
        for url in WARM_URLS:
            try:
                client.get(url)
            except Exception as exc:          # warming is best-effort
                print("warm-up skipped", url, exc)
    threading.Thread(target=work, daemon=True).start()


def main():
    warm_cache()
    port = int(os.environ.get("PORT", 5000))      # e.g. PORT=5001 python -m backend.app
    print(f"Dashboard: http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
