import pytest

GET_OK = [
    "/api/meta", "/api/summary", "/api/hourly", "/api/heatmap", "/api/daily",
    "/api/histogram?metric=speed", "/api/categories", "/api/hotspots?kind=dropoff&k=5",
    "/api/corridors?k=5", "/api/extremes?metric=distance&k=5", "/api/quality",
    "/api/trips?sort=speed&order=asc&page_size=5",
]


@pytest.mark.parametrize("url", GET_OK)
def test_endpoints_return_200(api_client, url):
    r = api_client.get(url)
    assert r.status_code == 200, r.get_data(as_text=True)


def test_summary_counts_match_quality_report(api_client):
    s = api_client.get("/api/summary").get_json()
    q = api_client.get("/api/quality").get_json()
    assert s["trips"] == q["rows_loaded"]
    assert q["rows_read"] == q["rows_loaded"] + q["rows_excluded"]
    assert s["median_duration_min"] <= s["p90_duration_min"]


def test_filters_narrow_results(api_client):
    all_n = api_client.get("/api/summary").get_json()["trips"]
    far = api_client.get("/api/summary?min_distance=5").get_json()["trips"]
    assert 0 < far < all_n
    both = api_client.get("/api/summary?min_distance=5&passengers=1").get_json()["trips"]
    assert both <= far


def test_hotspots_sorted_and_sum_to_at_most_total(api_client):
    h = api_client.get("/api/hotspots?k=10").get_json()
    counts = [x["trips"] for x in h["hotspots"]]
    assert counts == sorted(counts, reverse=True)
    assert sum(counts) <= h["total_trips"]


def test_table_sorting_and_paging(api_client):
    r = api_client.get("/api/trips?sort=distance&order=desc&page_size=10").get_json()
    d = [t["distance_km"] for t in r["trips"]]
    assert d == sorted(d, reverse=True) and len(d) == 10
    p2 = api_client.get("/api/trips?sort=distance&order=desc&page_size=10&page=2").get_json()
    assert p2["trips"][0]["id"] not in [t["id"] for t in r["trips"]]


def test_trip_detail(api_client):
    tid = api_client.get("/api/trips?page_size=1").get_json()["trips"][0]["id"]
    d = api_client.get(f"/api/trips/{tid}").get_json()
    assert d["source_id"] == tid and d["distance_km"] > 0
    assert api_client.get("/api/trips/does-not-exist").status_code == 404


@pytest.mark.parametrize("url", [
    "/api/summary?min_distance=abc", "/api/trips?sort=drop_table", "/api/summary?dow=9",
    "/api/summary?time_band=Never", "/api/histogram?metric=nope", "/api/hotspots?kind=x",
])
def test_bad_input_is_400(api_client, url):
    assert api_client.get(url).status_code == 400


def test_sql_injection_attempt_is_harmless(api_client):
    r = api_client.get("/api/summary?date_from=2016-01-01' OR '1'='1")
    assert r.status_code == 400            # rejected by validation, never reaches SQL
    assert api_client.get("/api/trips?passengers=1;DROP TABLE trips").status_code == 400
    assert api_client.get("/api/summary").get_json()["trips"] > 0   # table still there
