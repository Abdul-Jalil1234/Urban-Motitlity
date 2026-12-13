-- Urban Mobility Data Explorer - relational schema (SQLite, 3NF)
--
-- vendors ----< trips >---- zones   (pickup and dropoff are two FKs to zones)
--                 |
--                 +-- 1:1 -- trip_features   (derived attributes)
--
-- exclusion_reasons ----< excluded_trips     (audit log of rejected rows)
-- pipeline_runs                              (one row per pipeline execution)

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS vendors (
    vendor_id    INTEGER PRIMARY KEY,
    vendor_name  TEXT NOT NULL
);

-- Spatial dimension: the city is cut into a ~1 km grid. Every trip points at
-- two zones instead of repeating location attributes on millions of rows.
CREATE TABLE IF NOT EXISTS zones (
    zone_id     INTEGER PRIMARY KEY,           -- lat_bin * 100 + lon_bin
    lat_bin     INTEGER NOT NULL,
    lon_bin     INTEGER NOT NULL,
    center_lat  REAL    NOT NULL,
    center_lon  REAL    NOT NULL,
    landmark    TEXT,                          -- nearest well-known place (<= 1.2 km) or NULL
    UNIQUE (lat_bin, lon_bin)
);

CREATE TABLE IF NOT EXISTS trips (
    trip_pk            INTEGER PRIMARY KEY,
    source_id          TEXT    NOT NULL UNIQUE,    -- id from the raw file
    vendor_id          INTEGER NOT NULL REFERENCES vendors(vendor_id),
    pickup_datetime    TEXT    NOT NULL,           -- ISO 'YYYY-MM-DD HH:MM:SS'
    dropoff_datetime   TEXT    NOT NULL,
    passenger_count    INTEGER NOT NULL CHECK (passenger_count BETWEEN 1 AND 6),
    pickup_lat         REAL    NOT NULL,
    pickup_lon         REAL    NOT NULL,
    dropoff_lat        REAL    NOT NULL,
    dropoff_lon        REAL    NOT NULL,
    pickup_zone_id     INTEGER NOT NULL REFERENCES zones(zone_id),
    dropoff_zone_id    INTEGER NOT NULL REFERENCES zones(zone_id),
    store_and_fwd_flag TEXT    NOT NULL CHECK (store_and_fwd_flag IN ('Y','N')),
    duration_s         INTEGER NOT NULL CHECK (duration_s > 0),
    CHECK (dropoff_datetime > pickup_datetime)
);

-- Derived attributes live in their own 1:1 table so the raw facts stay separate
-- from values we computed (and can recompute if a formula changes).
CREATE TABLE IF NOT EXISTS trip_features (
    trip_pk         INTEGER PRIMARY KEY REFERENCES trips(trip_pk) ON DELETE CASCADE,
    distance_km     REAL    NOT NULL CHECK (distance_km > 0),   -- haversine
    speed_kmh       REAL    NOT NULL CHECK (speed_kmh > 0),
    pace_min_per_km REAL    NOT NULL,
    pickup_month    INTEGER NOT NULL CHECK (pickup_month BETWEEN 1 AND 12),
    pickup_dow      INTEGER NOT NULL CHECK (pickup_dow BETWEEN 0 AND 6),  -- 0 = Monday
    pickup_hour     INTEGER NOT NULL CHECK (pickup_hour BETWEEN 0 AND 23),
    time_band       TEXT    NOT NULL CHECK (time_band IN
                      ('Night','Morning','Midday','Afternoon','Evening')),
    is_weekend      INTEGER NOT NULL CHECK (is_weekend IN (0,1)),
    is_rush_hour    INTEGER NOT NULL CHECK (is_rush_hour IN (0,1))
);

CREATE TABLE IF NOT EXISTS exclusion_reasons (
    reason_code  TEXT PRIMARY KEY,
    description  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS excluded_trips (
    exclusion_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    source_row     INTEGER NOT NULL,               -- line number in the raw CSV
    source_id      TEXT,
    reason_code    TEXT NOT NULL REFERENCES exclusion_reasons(reason_code),
    detail         TEXT
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at     TEXT NOT NULL,
    input_file     TEXT NOT NULL,
    rows_read      INTEGER NOT NULL,
    rows_loaded    INTEGER NOT NULL,
    rows_excluded  INTEGER NOT NULL
);
