from backend.pipeline import cleaning, features


def good_row(**over):
    row = {
        "id": "id1", "vendor_id": "2", "pickup_datetime": "2016-03-14 17:24:55",
        "dropoff_datetime": "2016-03-14 17:32:30", "passenger_count": "1",
        "pickup_longitude": "-73.982155", "pickup_latitude": "40.767937",
        "dropoff_longitude": "-73.964630", "dropoff_latitude": "40.765602",
        "store_and_fwd_flag": "N", "trip_duration": "455",
    }
    row.update(over)
    return row


def reason(**over):
    rec, problem = cleaning.clean_row(good_row(**over), set())
    return None if problem is None else problem[0]


def test_valid_row_is_kept_with_features():
    rec, problem = cleaning.clean_row(good_row(), set())
    assert problem is None
    assert 1.4 < rec["distance_km"] < 1.6
    assert rec["pickup_dow"] == 0 and rec["pickup_hour"] == 17
    assert rec["is_rush_hour"] == 1 and rec["is_weekend"] == 0
    assert rec["time_band"] == "Afternoon"
    assert abs(rec["speed_kmh"] - rec["distance_km"] / (455 / 3600)) < 0.01


def test_each_rule_fires():
    assert reason(id="") == "missing_field"
    assert reason(pickup_datetime="garbage") == "bad_timestamp"
    assert reason(passenger_count="x") == "bad_number"
    assert reason(store_and_fwd_flag="maybe") == "bad_flag"
    assert reason(dropoff_datetime="2016-03-14 17:00:00", trip_duration="-1465") == "dropoff_not_after_pickup"
    assert reason(trip_duration="999") == "duration_mismatch"
    assert reason(dropoff_datetime="2016-03-14 17:25:05", trip_duration="10") == "duration_out_of_range"
    assert reason(passenger_count="0") == "invalid_passenger_count"
    assert reason(pickup_latitude="0", pickup_longitude="0") == "coordinates_outside_nyc"
    assert reason(dropoff_latitude="40.767937", dropoff_longitude="-73.982155") == "zero_distance"
    assert reason(dropoff_datetime="2016-03-14 17:24:56", trip_duration="1") == "duration_out_of_range"


def test_speed_rules():
    # ~1.5 km in 31 s ~ 175 km/h
    assert reason(dropoff_datetime="2016-03-14 17:25:26", trip_duration="31") == "impossible_speed"
    # ~1.5 km in 2 h ~ 0.75 km/h
    assert reason(dropoff_datetime="2016-03-14 19:24:55", trip_duration="7200") == "implausible_slow"


def test_duplicates_are_rejected():
    seen = set()
    assert cleaning.clean_row(good_row(), seen)[1] is None
    assert cleaning.clean_row(good_row(), seen)[1][0] == "duplicate_id"


def test_haversine_known_distance():
    # Times Square -> Grand Central is about 0.95 km
    d = features.haversine_km(40.7580, -73.9855, 40.7527, -73.9772)
    assert 0.8 < d < 1.1


def test_rush_hour_and_time_band():
    assert features.is_rush_hour(0, 8) == 1
    assert features.is_rush_hour(6, 8) == 0      # Sunday
    assert features.is_rush_hour(2, 12) == 0
    assert features.time_band(3) == "Night" and features.time_band(23) == "Evening"


def test_zone_labels_are_unique_and_directional():
    from backend.pipeline import landmarks
    # Financial District is isolated: one cell on top of it, one ~400 m south, one far away
    centers = {1: (40.7074, -74.0113), 2: (40.7040, -74.0113), 3: (40.50, -74.20)}
    labels = landmarks.label_zones(centers)
    assert labels[1] == "Financial District / Wall St"
    assert labels[2] == "Financial District / Wall St (S)"
    assert labels[3] is None
    assert len({v for v in labels.values() if v}) == 2
