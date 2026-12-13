// Trip explorer table, anomaly watch-list table, trip detail dialog, quality table.
import { api } from "./api.js";
import { $, escapeHtml, fmt } from "./util.js";

const COLUMNS = [
  { key: "pickup_datetime", label: "Pickup time", get: (t) => t.pickup },
  { key: null, label: "Route", get: (t) => `${t.pickup_area} → ${t.dropoff_area}` },
  { key: "distance", label: "Distance", num: true, get: (t) => `${t.distance_km.toFixed(1)} km` },
  { key: "duration", label: "Duration", num: true, get: (t) => `${t.duration_min.toFixed(1)} min` },
  { key: "speed", label: "Speed", num: true, get: (t) => `${t.speed_kmh.toFixed(1)} km/h` },
  { key: "passengers", label: "Pax", num: true, get: (t) => t.passengers },
  { key: null, label: "Vendor", num: true, get: (t) => t.vendor },
];

export function renderTrips(res, sort, order) {
  const head = COLUMNS.map((c) => {
    const sorted = c.key === sort;
    const arrow = sorted ? (order === "asc" ? " ▲" : " ▼") : "";
    return `<th class="${c.num ? "num" : ""} ${sorted ? "sorted" : ""}" ${c.key ? `data-sort="${c.key}"` : ""}>${c.label}${arrow}</th>`;
  }).join("");
  const body = res.trips.length
    ? res.trips.map((t) => `<tr class="click" data-id="${escapeHtml(t.id)}">${COLUMNS.map((c) =>
        `<td class="${c.num ? "num" : ""}">${escapeHtml(c.get(t))}</td>`).join("")}</tr>`).join("")
    : `<tr><td colspan="${COLUMNS.length}" class="empty">No trips match these filters.</td></tr>`;
  $("#trip-table").innerHTML = `<thead><tr>${head}</tr></thead><tbody>${body}</tbody>`;
  $("#page-info").textContent = `Page ${fmt(res.page)} of ${fmt(res.pages)} · ${fmt(res.total)} trips`;
  $("#prev").disabled = res.page <= 1;
  $("#next").disabled = res.page >= res.pages;
}

export function renderExtremes(list) {
  const rows = list.map((t) => `<tr><td>${t.rank}</td><td>${escapeHtml(t.pickup)}</td>
    <td class="num">${t.distance_km.toFixed(2)} km</td><td class="num">${t.duration_min.toFixed(1)} min</td>
    <td class="num">${t.speed_kmh.toFixed(1)} km/h</td><td class="num">${t.passengers}</td>
    <td><code>${escapeHtml(t.id)}</code></td></tr>`).join("");
  $("#extreme-table").innerHTML = `<thead><tr><th>#</th><th>Pickup time</th><th class="num">Distance</th>
    <th class="num">Duration</th><th class="num">Speed</th><th class="num">Pax</th><th>Trip id</th></tr></thead>
    <tbody>${rows || '<tr><td colspan="7" class="empty">No trips match these filters.</td></tr>'}</tbody>`;
}

export function renderQuality(samples) {
  $("#quality-table").innerHTML = `<thead><tr><th>Row</th><th>Reason</th><th>Detail</th></tr></thead><tbody>${
    samples.map((s) => `<tr><td>${s.source_row}</td><td>${escapeHtml(s.reason_code.replaceAll("_", " "))}</td>
      <td>${escapeHtml(s.detail)}</td></tr>`).join("")}</tbody>`;
}

export async function showTrip(id) {
  const d = await api(`/api/trips/${encodeURIComponent(id)}`);
  const rows = [
    ["Trip id", d.source_id], ["Vendor", `${d.vendor_id} · ${d.vendor_name}`],
    ["Picked up", `${d.pickup_dow_name} ${d.pickup_datetime}`], ["Dropped off", d.dropoff_datetime],
    ["Duration", `${(d.duration_s / 60).toFixed(1)} min`], ["Distance", `${d.distance_km.toFixed(2)} km (straight line)`],
    ["Average speed", `${d.speed_kmh.toFixed(1)} km/h`], ["Passengers", d.passenger_count],
    ["Time of day", `${d.time_band}${d.is_rush_hour ? " · rush hour" : ""}${d.is_weekend ? " · weekend" : ""}`],
    ["Pickup", `${d.pl || "zone " + d.pickup_zone_id} (${d.pickup_lat}, ${d.pickup_lon})`],
    ["Drop-off", `${d.dl || "zone " + d.dropoff_zone_id} (${d.dropoff_lat}, ${d.dropoff_lon})`],
    ["Store & forward", d.store_and_fwd_flag === "Y" ? "Yes (offline when recorded)" : "No"],
  ];
  $("#trip-detail").innerHTML = rows.map(([k, v]) => `<dt>${escapeHtml(k)}</dt><dd>${escapeHtml(v)}</dd>`).join("");
  $("#trip-dialog").showModal();
}
