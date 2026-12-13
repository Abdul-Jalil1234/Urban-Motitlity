"""Row-level validation of the raw NYC taxi file.

`clean_row` returns either a cleaned record or an exclusion (reason code +
human-readable detail). Nothing is dropped silently: every rejected row is
logged by the caller.

Checks run cheapest-first so obviously broken rows are rejected quickly.
"""
from datetime import datetime

from backend import config
from backend.pipeline import features

REASONS = {
    "missing_field": "A required field is empty or the row is malformed.",
    "duplicate_id": "The trip id already appeared earlier in the file.",
    "bad_timestamp": "Pickup or dropoff timestamp cannot be parsed.",
    "bad_number": "A numeric field (coordinates, passengers, duration) is not a valid number.",
    "bad_flag": "store_and_fwd_flag is neither 'Y' nor 'N'.",
    "bad_vendor": "vendor_id is not a valid integer.",
    "dropoff_not_after_pickup": "Dropoff time is not after pickup time.",
    "duration_mismatch": "trip_duration differs from dropoff - pickup by more than 1 second.",
    "duration_out_of_range": "Duration is outside the plausible range (too short or too long).",
    "invalid_passenger_count": "Passenger count outside 1-6 (0 passengers means no fare).",
    "coordinates_outside_nyc": "Pickup or dropoff lies outside the NYC bounding box.",
    "zero_distance": "Straight-line distance under 50 m: the taxi did not really go anywhere.",
    "impossible_speed": "Average speed above 100 km/h - physically impossible in NYC.",
    "implausible_slow": "Average speed below 1 km/h - slower than walking; meter left running.",
}

REQUIRED = ("id", "vendor_id", "pickup_datetime", "dropoff_datetime", "passenger_count",
            "pickup_longitude", "pickup_latitude", "dropoff_longitude",
            "dropoff_latitude", "store_and_fwd_flag", "trip_duration")


def parse_ts(text):
    """Fast 'YYYY-MM-DD HH:MM:SS' parser (strptime is ~10x slower on 1.4M rows)."""
    if len(text) != 19 or text[4] != "-" or text[10] != " " or text[13] != ":":
        raise ValueError(text)
    return datetime(int(text[0:4]), int(text[5:7]), int(text[8:10]),
                    int(text[11:13]), int(text[14:16]), int(text[17:19]))


def clean_row(row, seen_ids):
    """Return (record, None) if valid, else (None, (reason_code, detail))."""
    # 1. missing values -------------------------------------------------------
    for col in REQUIRED:
        value = row.get(col)
        if value is None or not str(value).strip():
            return None, ("missing_field", f"empty column '{col}'")
    rid = row["id"].strip()

    # 2. duplicates -----------------------------------------------------------
    if rid in seen_ids:
        return None, ("duplicate_id", f"id {rid} seen before")

    # 3. types ----------------------------------------------------------------
    try:
        vendor = int(row["vendor_id"])
    except ValueError:
        return None, ("bad_vendor", f"vendor_id={row['vendor_id']!r}")
    try:
        pickup = parse_ts(row["pickup_datetime"].strip())
        dropoff = parse_ts(row["dropoff_datetime"].strip())
    except ValueError:
        return None, ("bad_timestamp",
                      f"{row['pickup_datetime']!r} / {row['dropoff_datetime']!r}")
    try:
        passengers = int(row["passenger_count"])
        duration = int(float(row["trip_duration"]))
        plat, plon = float(row["pickup_latitude"]), float(row["pickup_longitude"])
        dlat, dlon = float(row["dropoff_latitude"]), float(row["dropoff_longitude"])
    except ValueError:
        return None, ("bad_number", "non-numeric value in numeric column")
    flag = row["store_and_fwd_flag"].strip().upper()
    if flag not in ("Y", "N"):
        return None, ("bad_flag", f"store_and_fwd_flag={row['store_and_fwd_flag']!r}")

    # 4. time consistency -----------------------------------------------------
    computed = int((dropoff - pickup).total_seconds())
    if computed <= 0:
        return None, ("dropoff_not_after_pickup", f"{pickup} -> {dropoff}")
    if abs(computed - duration) > 1:
        return None, ("duration_mismatch", f"reported={duration}s computed={computed}s")
    if not config.MIN_DURATION_S <= duration <= config.MAX_DURATION_S:
        return None, ("duration_out_of_range", f"{duration}s")

    # 5. domain rules ---------------------------------------------------------
    if not config.MIN_PASSENGERS <= passengers <= config.MAX_PASSENGERS:
        return None, ("invalid_passenger_count", f"passenger_count={passengers}")
    for lat, lon in ((plat, plon), (dlat, dlon)):
        if not (config.LAT_MIN <= lat <= config.LAT_MAX
                and config.LON_MIN <= lon <= config.LON_MAX):
            return None, ("coordinates_outside_nyc",
                          f"pickup=({plat},{plon}) dropoff=({dlat},{dlon})")

    # 6. geometry / physics (needs the derived distance) ----------------------
    distance = features.haversine_km(plat, plon, dlat, dlon)
    if distance < config.MIN_DISTANCE_KM:
        return None, ("zero_distance", f"{distance * 1000:.0f} m in {duration}s")
    speed = distance / (duration / 3600.0)
    if speed > config.MAX_SPEED_KMH:
        return None, ("impossible_speed", f"{speed:.1f} km/h ({distance:.2f} km in {duration}s)")
    if speed < config.MIN_SPEED_KMH:
        return None, ("implausible_slow", f"{speed:.2f} km/h ({distance:.2f} km in {duration}s)")

    seen_ids.add(rid)
    feats = features.compute_features(pickup, distance, duration)
    return {
        "source_id": rid,
        "vendor_id": vendor,
        "pickup_datetime": pickup.strftime("%Y-%m-%d %H:%M:%S"),
        "dropoff_datetime": dropoff.strftime("%Y-%m-%d %H:%M:%S"),
        "passenger_count": passengers,
        "pickup_lat": round(plat, 6), "pickup_lon": round(plon, 6),
        "dropoff_lat": round(dlat, 6), "dropoff_lon": round(dlon, 6),
        "pickup_zone_id": features.zone_id(plat, plon),
        "dropoff_zone_id": features.zone_id(dlat, dlon),
        "store_and_fwd_flag": flag,
        "duration_s": duration,
        **feats,
    }, None
