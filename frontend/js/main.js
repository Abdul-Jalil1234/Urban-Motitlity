// Dashboard controller: loads data for the current filters and updates every panel.
import { api } from "./api.js";
import * as charts from "./charts.js";
import * as filters from "./filters.js";
import * as heatmap from "./heatmap.js";
import * as map from "./map.js";
import * as tables from "./tables.js";
import { $, $$, DAYS, escapeHtml, fmt, hourLabel, niceDate, pct } from "./util.js";

const ui = { heat: "trips", mapKind: "pickup", hist: "distance", extreme: "speed",
  sort: "pickup_datetime", order: "desc", page: 1, pageSize: 25, corridors: false };
let current = {};            // active filter params
let ticket = 0;              // guards against out-of-order responses

const loading = (on) => { $("#loading").hidden = !on; };
const setCaption = (id, html) => { $(id).innerHTML = html; };

// ---- panels ---------------------------------------------------------------
async function loadKpis(p) {
  const s = await api("/api/summary", p);
  const items = [
    [fmt(s.trips), "", "Trips"], [fmt(s.avg_distance_km, 1), "km", "Average distance"],
    [fmt(s.median_duration_min, 1), "min", "Median duration"], [fmt(s.p90_duration_min, 1), "min", "90th percentile duration"],
    [fmt(s.avg_speed_kmh, 1), "km/h", "Average speed"], [pct(s.rush_share, 0), "", "Share in rush hour"],
  ];
  $("#kpis").innerHTML = items.map(([v, u, l]) =>
    `<div class="kpi"><div class="v">${v}<small>${u}</small></div><div class="l">${l}</div></div>`).join("");
  return s;
}

async function loadRhythm(p) {
  const [hourly, heat] = await Promise.all([api("/api/hourly", p), api("/api/heatmap", p)]);
  charts.hourly(hourly);
  state.heat = heat;
  heatmap.render(heat, ui.heat);
  const live = hourly.filter((h) => h.trips > 0);
  if (!live.length) return setCaption("#rhythm-caption", "No trips match these filters.");
  const busiest = live.reduce((a, b) => (b.trips > a.trips ? b : a));
  const slowest = live.reduce((a, b) => (b.median_speed_kmh < a.median_speed_kmh ? b : a));
  const fastest = live.reduce((a, b) => (b.median_speed_kmh > a.median_speed_kmh ? b : a));
  setCaption("#rhythm-caption",
    `The busiest hour starts at <b>${hourLabel(busiest.hour)}</b> (${fmt(busiest.trips)} trips). Streets move slowest around
     <b>${hourLabel(slowest.hour)}</b> (median ${fmt(slowest.median_speed_kmh, 1)} km/h) and fastest at
     <b>${hourLabel(fastest.hour)}</b> (${fmt(fastest.median_speed_kmh, 1)} km/h), about
     <b>${fmt(fastest.median_speed_kmh / slowest.median_speed_kmh, 1)}×</b> faster.`);
}

async function loadMap(p) {
  const [hot, cor] = await Promise.all([
    api("/api/hotspots", { ...p, kind: ui.mapKind, k: 150 }),
    api("/api/corridors", { ...p, k: 10 }),
  ]);
  map.drawHotspots(hot, ui.mapKind, pickZone);
  map.drawCorridors(cor, ui.corridors);
  map.renderLists(hot, cor, pickZone);
  state.corridors = cor;
  const top5 = hot.hotspots.slice(0, 5).reduce((s, h) => s + h.share, 0);
  setCaption("#where-caption", hot.hotspots.length
    ? `Across <b>${fmt(hot.zones_seen)}</b> active ~1 km grid cells, the top five (<b>${hot.hotspots.slice(0, 3).map((h) => escapeHtml(h.name)).join(", ")}</b> …)
       account for <b>${pct(top5, 0)}</b> of all ${ui.mapKind === "pickup" ? "pickups" : "drop-offs"}.
       Ranked with a hand-written hash counter + min-heap.`
    : "No trips match these filters.");
}

function pickZone(h) {
  filters.setZoneFilter({ id: h.zone_id, kind: ui.mapKind, name: h.name });
}

async function loadCalendar(p) {
  const daily = await api("/api/daily", p);
  if (!daily.length) return setCaption("#calendar-caption", "No trips match these filters.");
  const avg = daily.reduce((s, d) => s + d.trips, 0) / daily.length;
  const low = daily.reduce((a, b) => (b.trips < a.trips ? b : a));
  charts.daily(daily, low.date);
  const storm = low.date === "2016-01-23"
    ? " That was <b>Winter Storm Jonas</b>, the blizzard that buried the city in over two feet of snow." : "";
  setCaption("#calendar-caption",
    `The quietest day was <b>${niceDate(low.date)}</b> with just <b>${fmt(low.trips)}</b> trips, <b>${pct(1 - low.trips / avg, 0)}</b> below the
     ${fmt(avg)}-trip daily average.${storm}`);
}

async function loadShape(p) {
  const h = await api("/api/histogram", { ...p, metric: ui.hist });
  charts.histogram(h);
  const total = h.counts.reduce((a, b) => a + b, 0);
  if (!total) return setCaption("#shape-caption", "No trips match these filters.");
  let run = 0, i = 0;
  while (i < h.counts.length - 1 && run + h.counts[i] < total / 2) run += h.counts[i++];
  const noun = { distance: "distance", duration: "duration", speed: "speed" }[ui.hist];
  setCaption("#shape-caption",
    `Half of all trips have a ${noun} below roughly <b>${h.labels[i].split("-")[1] ?? h.labels[i]} ${h.unit}</b>; the long right tail
     (${h.labels.at(-1)} ${h.unit}: ${fmt(h.counts.at(-1))} trips) is what drags averages above medians.`);
}

async function loadRiders(p) {
  const c = await api("/api/categories", p);
  charts.timeBands(c.time_bands);
  charts.passengers(c.passengers_by_vendor, c.vendors);
  charts.vendors(c.vendors);
  const big = c.passengers_by_vendor.filter((r) => r.count >= 5);
  const bigTotal = big.reduce((s, r) => s + r.trips, 0);
  const bigV2 = big.filter((r) => r.vendor_id === 2).reduce((s, r) => s + r.trips, 0);
  const [v1, v2] = [1, 2].map((id) => c.vendors.find((v) => v.vendor_id === id));
  if (bigTotal && v1 && v2) {
    setCaption("#riders-caption",
      `Vendor 2 logs <b>${pct(bigV2 / bigTotal, 1)}</b> of all 5–6 passenger trips and averages <b>${v2.avg_passengers}</b> passengers per trip against
       Vendor 1's <b>${v1.avg_passengers}</b>. Only Vendor 1 ever reports the store-and-forward flag (${fmt(v1.store_and_fwd)} trips). The two
       vendors' devices record the same city differently, so passenger counts are a <b>measurement artefact</b>, not a rider behaviour.`);
  } else {
    setCaption("#riders-caption", "Narrow the filters less to compare vendors.");
  }
}

async function loadExtremes(p) {
  tables.renderExtremes(await api("/api/extremes", { ...p, metric: ui.extreme, k: 10 }));
}

async function loadTable(p) {
  const res = await api("/api/trips", { ...p, sort: ui.sort, order: ui.order, page: ui.page, page_size: ui.pageSize });
  tables.renderTrips(res, ui.sort, ui.order);
  setCaption("#table-caption", `<b>${fmt(res.total)}</b> trips match. Click a column to sort and a row for details.`);
}

async function loadQuality() {
  const q = await api("/api/quality");
  charts.quality(q.reasons);
  tables.renderQuality(q.samples);
  const top = q.reasons[0];
  setCaption("#quality-caption",
    `Of <b>${fmt(q.rows_read)}</b> raw rows, <b>${fmt(q.rows_loaded)}</b> were kept and <b>${fmt(q.rows_excluded)}</b>
     (${pct(q.rows_excluded / q.rows_read, 2)}) were excluded and logged. The biggest culprit: <b>${escapeHtml(top.code.replaceAll("_", " "))}</b>
     (${fmt(top.count)}). Nothing is dropped silently.`);
}

// ---- orchestration --------------------------------------------------------
const state = {};
async function guard(name, fn) {
  try { await fn(); } catch (e) { console.error(name, e); }
}

async function refresh(p = current, { quality = false } = {}) {
  current = p;
  ui.page = 1;
  const mine = ++ticket;
  loading(true);
  await Promise.all([
    guard("kpis", () => loadKpis(p)), guard("rhythm", () => loadRhythm(p)), guard("map", () => loadMap(p)),
    guard("calendar", () => loadCalendar(p)), guard("shape", () => loadShape(p)),
    guard("riders", () => loadRiders(p)), guard("extremes", () => loadExtremes(p)),
    guard("table", () => loadTable(p)), quality ? guard("quality", loadQuality) : null,
  ]);
  if (mine === ticket) loading(false);
}

function segmented(id, key, onChange) {
  $$(`${id} button`).forEach((b) => b.addEventListener("click", () => {
    $$(`${id} button`).forEach((x) => x.classList.toggle("on", x === b));
    ui[key] = b.dataset.m || b.dataset.k;
    onChange();
  }));
}

function wireControls() {
  segmented("#heat-metric", "heat", () => heatmap.render(state.heat, ui.heat));
  segmented("#map-kind", "mapKind", () => guard("map", () => loadMap(current)));
  segmented("#hist-metric", "hist", () => guard("shape", () => loadShape(current)));
  segmented("#extreme-metric", "extreme", () => guard("extremes", () => loadExtremes(current)));
  $("#show-corridors").addEventListener("change", (e) => {
    ui.corridors = e.target.checked;
    map.drawCorridors(state.corridors || [], ui.corridors);
  });
  $("#trip-table").addEventListener("click", (e) => {
    const th = e.target.closest("th[data-sort]");
    if (th) {
      const key = th.dataset.sort;
      ui.order = ui.sort === key && ui.order === "desc" ? "asc" : "desc";
      ui.sort = key; ui.page = 1;
      return guard("table", () => loadTable(current));
    }
    const tr = e.target.closest("tr[data-id]");
    if (tr) guard("detail", () => tables.showTrip(tr.dataset.id));
  });
  $("#prev").addEventListener("click", () => { ui.page--; guard("table", () => loadTable(current)); });
  $("#next").addEventListener("click", () => { ui.page++; guard("table", () => loadTable(current)); });
  $("#page-size").addEventListener("change", (e) => { ui.pageSize = +e.target.value; ui.page = 1; guard("table", () => loadTable(current)); });
}

async function start() {
  try {
    const meta = await api("/api/meta");
    map.init();
    filters.init(meta, (p) => refresh(p));
    wireControls();
    await refresh({}, { quality: true });
  } catch (e) {
    loading(false);
    document.querySelector("main").insertAdjacentHTML("afterbegin",
      `<p class="error">Could not reach the API: ${escapeHtml(e.message)}. Did you run the pipeline and start the server?</p>`);
  }
}
start();
