"""Database access helpers: read-only connection and the shared filter builder."""
import sqlite3
from datetime import datetime

from backend import config


class FilterError(ValueError):
    """Raised for an invalid query-string parameter (becomes HTTP 400)."""


def connect(path=None):
    path = path or config.DB_PATH
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found - run `python -m backend.pipeline.run` first")
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


# Base relation used by every analytic query.
FROM = "FROM trips t JOIN trip_features f ON f.trip_pk = t.trip_pk"


def _num(args, name, cast=float):
    raw = args.get(name)
    if raw is None or raw == "":
        return None
    try:
        return cast(raw)
    except ValueError:
        raise FilterError(f"'{name}' must be a number, got {raw!r}")


def _date(args, name):
    raw = args.get(name)
    if not raw:
        return None
    try:
        return datetime.strptime(raw, "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise FilterError(f"'{name}' must be a date like 2016-03-14")


def _int_list(args, name, lo, hi):
    raw = args.get(name)
    if not raw:
        return None
    out = []
    for part in raw.split(","):
        try:
            v = int(part)
        except ValueError:
            raise FilterError(f"'{name}' must be a comma-separated list of integers")
        if not lo <= v <= hi:
            raise FilterError(f"'{name}' values must be between {lo} and {hi}")
        out.append(v)
    return out


def build_where(args):
    """Translate query-string filters into (sql_fragment, params).

    Every value is bound as a parameter - user input is never concatenated into
    SQL. Returns a fragment that starts with ' WHERE ' (or '' if no filters).
    """
    clauses, params = [], []

    def add(sql, *vals):
        clauses.append(sql)
        params.extend(vals)

    date_from, date_to = _date(args, "date_from"), _date(args, "date_to")
    if date_from:
        add("t.pickup_datetime >= ?", date_from + " 00:00:00")
    if date_to:
        add("t.pickup_datetime <= ?", date_to + " 23:59:59")

    hour_from, hour_to = _num(args, "hour_from", int), _num(args, "hour_to", int)
    if hour_from is not None:
        add("f.pickup_hour >= ?", hour_from)
    if hour_to is not None:
        add("f.pickup_hour <= ?", hour_to)

    dows = _int_list(args, "dow", 0, 6)
    if dows:
        add(f"f.pickup_dow IN ({','.join('?' * len(dows))})", *dows)

    band = args.get("time_band")
    if band:
        if band not in ("Night", "Morning", "Midday", "Afternoon", "Evening"):
            raise FilterError("invalid time_band")
        add("f.time_band = ?", band)

    for name, col in (("min_distance", "f.distance_km >= ?"), ("max_distance", "f.distance_km <= ?"),
                      ("min_speed", "f.speed_kmh >= ?"), ("max_speed", "f.speed_kmh <= ?")):
        v = _num(args, name)
        if v is not None:
            add(col, v)
    for name, col in (("min_duration", "t.duration_s >= ?"), ("max_duration", "t.duration_s <= ?")):
        v = _num(args, name)            # minutes in the UI, seconds in the DB
        if v is not None:
            add(col, v * 60)

    pax = _int_list(args, "passengers", 1, 6)
    if pax:
        add(f"t.passenger_count IN ({','.join('?' * len(pax))})", *pax)
    vendor = _num(args, "vendor", int)
    if vendor is not None:
        add("t.vendor_id = ?", vendor)
    for name, col in (("pickup_zone", "t.pickup_zone_id = ?"), ("dropoff_zone", "t.dropoff_zone_id = ?")):
        v = _num(args, name, int)
        if v is not None:
            add(col, v)
    for name, col in (("rush", "f.is_rush_hour = ?"), ("weekend", "f.is_weekend = ?")):
        v = _num(args, name, int)
        if v is not None:
            add(col, 1 if v else 0)

    return (" WHERE " + " AND ".join(clauses)) if clauses else "", params
