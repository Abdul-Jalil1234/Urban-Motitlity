"""Regenerate docs/Technical_Report.pdf (and its figures) from the current database.

    python docs/build_report.py [--bench-seconds 36]

Run it AFTER the pipeline, so every number and chart in the report reflects your
data (the full train.csv if that is what you loaded). It needs the optional
tooling:   pip install playwright && playwright install chromium

It (1) computes the statistics quoted in the report through the same API the
dashboard uses, (2) starts the dashboard on a spare port and screenshots the
charts, (3) fills docs/report_template.html and prints it to PDF.
"""
import argparse
import csv
import re
import sys
import threading
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend import config  # noqa: E402
from backend.app import app, db  # noqa: E402

DOCS = ROOT / "docs"
IMG = DOCS / "img"
PORT = 5099


def stats(bench_seconds):
    c = app.test_client()
    get = lambda u: c.get(u).get_json()  # noqa: E731
    quality, hourly, daily = get("/api/quality"), get("/api/hourly"), get("/api/daily")
    cats, hot = get("/api/categories"), get("/api/hotspots?kind=pickup&k=300")
    meta = get("/api/meta")
    live = [h for h in hourly if h["trips"]]
    busiest = max(live, key=lambda h: h["trips"])
    slow = min(live, key=lambda h: h["median_speed_kmh"])
    fast = max(live, key=lambda h: h["median_speed_kmh"])
    avg_trips = sum(d["trips"] for d in daily) / len(daily)
    low_i = min(range(len(daily)), key=lambda i: daily[i]["trips"])
    low = daily[low_i]
    nxt = daily[low_i + 1]["trips"] if low_i + 1 < len(daily) else avg_trips

    con = db()
    weekday = {r[0]: r[1] for r in con.execute(
        "SELECT is_rush_hour, AVG(speed_kmh) FROM trip_features WHERE is_weekend = 0 GROUP BY 1")}
    airport = {}
    for name in ("JFK", "LaGuardia"):
        r = con.execute(
            "SELECT AVG(f.distance_km), AVG(t.duration_s)/60.0 FROM trips t JOIN trip_features f USING(trip_pk) "
            "JOIN zones z ON z.zone_id = t.pickup_zone_id WHERE z.landmark LIKE ?", (f"{name}%",)).fetchone()
        airport[name] = r

    zero = []
    if config.EXCLUDED_LOG.exists():
        with open(config.EXCLUDED_LOG, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if row["reason_code"] == "zero_distance":
                    m = re.search(r"in (\d+)s", row["detail"])
                    if m:
                        zero.append(int(m.group(1)))
    zero.sort()
    by_vendor = {v["vendor_id"]: v for v in cats["vendors"]}
    big = [r for r in cats["passengers_by_vendor"] if r["count"] >= 5]
    big_total = sum(r["trips"] for r in big) or 1
    big_v2 = sum(r["trips"] for r in big if r["vendor_id"] == 2)

    reasons = "".join(
        f"<tr><td><code>{r['code']}</code></td><td>{r['count']:,}</td><td>{r['description']}</td></tr>"
        for r in quality["reasons"])
    top5 = hot["hotspots"][:5]
    f = lambda x, d=1: f"{x:,.{d}f}"  # noqa: E731
    return {
        "date_min": meta["date_min"], "date_max": meta["date_max"],
        "rows_read": f"{quality['rows_read']:,}", "rows_loaded": f"{quality['rows_loaded']:,}",
        "rows_excluded": f"{quality['rows_excluded']:,}", "input_file": quality["input_file"],
        "pct_excluded": f(100 * quality["rows_excluded"] / quality["rows_read"], 2),
        "reason_table": "<table><tr><th>Rule that fired</th><th>Rows</th><th>Meaning</th></tr>" + reasons + "</table>",
        "zero_n": f"{len(zero):,}", "zero_median_min": f(zero[len(zero) // 2] / 60) if zero else "n/a",
        "zero_over10": f"{sum(d > 600 for d in zero):,}",
        "bench_seconds": bench_seconds, "zones_n": f"{hot['zones_seen']:,}",
        "busiest_hour": f"{busiest['hour']:02d}", "busiest_trips": f"{busiest['trips']:,}",
        "slow_hour": f"{slow['hour']:02d}", "slow_speed": f(slow["median_speed_kmh"]),
        "fast_hour": f"{fast['hour']:02d}", "fast_speed": f(fast["median_speed_kmh"]),
        "speed_ratio": f(fast["median_speed_kmh"] / slow["median_speed_kmh"]),
        "rush_speed": f(weekday.get(1, 0)), "offpeak_speed": f(weekday.get(0, 0)),
        "low_date": low["date"], "low_trips": f"{low['trips']:,}", "avg_trips": f"{avg_trips:,.0f}",
        "storm_drop": f"{100 * (1 - low['trips'] / avg_trips):.0f}",
        "next_drop": f"{100 * (1 - nxt / avg_trips):.0f}",
        "v2_big_share": f(100 * big_v2 / big_total), "v2_pax": f(by_vendor[2]["avg_passengers"], 2),
        "v1_pax": f(by_vendor[1]["avg_passengers"], 2), "v1_sf": f"{by_vendor[1]['store_and_fwd']:,}",
        "top3": ", ".join(h["name"] for h in top5[:3]),
        "top5_share": f(100 * sum(h["share"] for h in top5)),
        "jfk_km": f(airport["JFK"][0]), "jfk_min": f(airport["JFK"][1], 0),
    }


def screenshots():
    from playwright.sync_api import sync_playwright
    from werkzeug.serving import make_server

    server = make_server("127.0.0.1", PORT, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    IMG.mkdir(parents=True, exist_ok=True)
    shots = {"dashboard-top": None, "insight1-rhythm": "#rhythm .grid", "insight2-blizzard": "#calendar .card",
             "insight3-vendors": "#riders .grid", "hotspots": "#where .map-grid", "quality": "#quality .grid"}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1360, "height": 900}, device_scale_factor=2)
        page.goto(f"http://127.0.0.1:{PORT}/")
        page.wait_for_timeout(3500)
        for name, selector in shots.items():
            target = IMG / f"{name}.png"
            (page.screenshot(path=target) if selector is None else page.locator(selector).screenshot(path=target))
        browser.close()
    server.shutdown()


def render_pdf(values):
    from playwright.sync_api import sync_playwright
    html = Template((DOCS / "report_template.html").read_text(encoding="utf-8")).safe_substitute(values)
    out_html = DOCS / "report.html"
    out_html.write_text(html, encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(out_html.as_uri())
        page.wait_for_timeout(500)
        page.pdf(path=str(DOCS / "Technical_Report.pdf"), format="A4", print_background=True,
                 margin={"top": "12mm", "bottom": "12mm", "left": "13mm", "right": "13mm"})
        browser.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench-seconds", default="36",
                    help="pipeline wall-clock seconds quoted in the report (from the pipeline's own output)")
    args = ap.parse_args()
    values = stats(args.bench_seconds)
    screenshots()
    render_pdf(values)
    print("wrote docs/Technical_Report.pdf and docs/report.html")


if __name__ == "__main__":
    main()
