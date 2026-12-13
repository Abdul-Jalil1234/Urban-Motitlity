-- Indexes are created AFTER the bulk load (much faster than maintaining them
-- row by row). Each one maps to a dashboard filter or sort.

-- time filters / ordering
CREATE INDEX IF NOT EXISTS idx_trips_pickup_dt     ON trips(pickup_datetime);
-- location filters and hotspot ranking
CREATE INDEX IF NOT EXISTS idx_trips_pickup_zone   ON trips(pickup_zone_id);
CREATE INDEX IF NOT EXISTS idx_trips_dropoff_zone  ON trips(dropoff_zone_id);
-- categorical filters
CREATE INDEX IF NOT EXISTS idx_trips_vendor        ON trips(vendor_id);
CREATE INDEX IF NOT EXISTS idx_trips_passengers    ON trips(passenger_count);
-- sort / range on duration
CREATE INDEX IF NOT EXISTS idx_trips_duration      ON trips(duration_s);

-- "rhythm of the city" queries group by (dow, hour)
CREATE INDEX IF NOT EXISTS idx_feat_dow_hour       ON trip_features(pickup_dow, pickup_hour);
CREATE INDEX IF NOT EXISTS idx_feat_distance       ON trip_features(distance_km);
CREATE INDEX IF NOT EXISTS idx_feat_speed          ON trip_features(speed_kmh);
CREATE INDEX IF NOT EXISTS idx_feat_band           ON trip_features(time_band);
CREATE INDEX IF NOT EXISTS idx_feat_month          ON trip_features(pickup_month);

CREATE INDEX IF NOT EXISTS idx_excluded_reason     ON excluded_trips(reason_code);
