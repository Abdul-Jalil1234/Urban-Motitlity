"""Derived features. Every formula is justified in docs/report.md.

1. distance_km      - haversine great-circle distance. The raw data has no
                      distance column, only coordinates, so this is the basis
                      for everything else. (Straight-line distance understates
                      real road distance, so speeds are a lower bound.)
2. speed_kmh        - distance_km / hours. Proxy for congestion: the same trip
                      is slower when streets are clogged.
3. pace_min_per_km  - inverse of speed; easier to read for "how long per km".
4. time_band        - Night/Morning/Midday/Afternoon/Evening from pickup hour.
5. is_rush_hour     - weekday 07-09h or 16-19h (commuter peaks).
6. is_weekend       - Saturday or Sunday.
"""
import math

from backend import config

EARTH_RADIUS_KM = 6371.0088


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def time_band(hour):
    if hour < 6:
        return "Night"
    if hour < 10:
        return "Morning"
    if hour < 15:
        return "Midday"
    if hour < 19:
        return "Afternoon"
    return "Evening"


def is_rush_hour(dow, hour):
    if dow >= 5:  # weekend
        return 0
    return int(any(hour in r for r in config.RUSH_HOURS))


def zone_bins(lat, lon):
    size = config.ZONE_SIZE_DEG
    lat_bin = int((lat - config.LAT_MIN) / size)
    lon_bin = int((lon - config.LON_MIN) / size)
    return lat_bin, lon_bin


def zone_id(lat, lon):
    lat_bin, lon_bin = zone_bins(lat, lon)
    return lat_bin * config.ZONE_ID_STRIDE + lon_bin


def zone_center(zid):
    lat_bin, lon_bin = divmod(zid, config.ZONE_ID_STRIDE)
    size = config.ZONE_SIZE_DEG
    return (config.LAT_MIN + (lat_bin + 0.5) * size,
            config.LON_MIN + (lon_bin + 0.5) * size)


def compute_features(pickup_dt, distance_km, duration_s):
    hours = duration_s / 3600.0
    speed = distance_km / hours
    dow = pickup_dt.weekday()
    hour = pickup_dt.hour
    return {
        "distance_km": round(distance_km, 4),
        "speed_kmh": round(speed, 3),
        "pace_min_per_km": round(60.0 / speed, 3),
        "pickup_month": pickup_dt.month,
        "pickup_dow": dow,
        "pickup_hour": hour,
        "time_band": time_band(hour),
        "is_weekend": int(dow >= 5),
        "is_rush_hour": is_rush_hour(dow, hour),
    }
