// Leaflet hotspot map: circles sized by trip count, optional corridor lines.
import { $, escapeHtml, fmt, pct } from "./util.js";

let map, circleLayer, lineLayer;

export function init() {
  map = L.map("map", { zoomControl: true, scrollWheelZoom: false }).setView([40.74, -73.97], 11);
  // OpenStreetMap's public tile server: no API key needed (attribution required).
  // Tiles need internet; the circles still draw without them. A CSS filter in
  // style.css darkens the tiles to match the dashboard theme.
  const tiles = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19, attribution: "© <a href='https://www.openstreetmap.org/copyright'>OpenStreetMap</a> contributors",
  }).addTo(map);
  let warned = false;
  tiles.on("tileerror", () => {
    if (warned) return;
    warned = true;
    document.getElementById("map").insertAdjacentHTML("afterend",
      '<p class="hint">Street tiles could not load (offline or blocked). The hotspot circles are still accurate.</p>');
  });
  circleLayer = L.layerGroup().addTo(map);
  lineLayer = L.layerGroup().addTo(map);
}

export function drawHotspots(data, kind, onPick) {
  circleLayer.clearLayers();
  const max = Math.max(...data.hotspots.map((h) => h.trips), 1);
  const color = kind === "pickup" ? "#ffc20e" : "#2dd4bf";
  for (const h of data.hotspots) {
    const radius = 4 + 22 * Math.sqrt(h.trips / max);
    const marker = L.circleMarker([h.lat, h.lon], {
      radius, color, weight: h.rank <= 10 ? 2 : 1, fillColor: color, fillOpacity: h.rank <= 10 ? 0.5 : 0.28,
    }).bindPopup(`<b>${escapeHtml(h.name)}</b><br>${fmt(h.trips)} ${kind === "pickup" ? "pickups" : "drop-offs"} (${pct(h.share)})<br>
      <button type="button" class="btn" data-pick style="margin-top:6px;padding:4px 10px">Filter to this area</button>`);
    marker.on("popupopen", () => {
      marker.getPopup().getElement()?.querySelector("[data-pick]")
        ?.addEventListener("click", () => { marker.closePopup(); onPick(h); }, { once: true });
    });
    marker.addTo(circleLayer);
  }
  // Frame the busiest 40 zones (the airports would otherwise zoom the map way out).
  const pts = data.hotspots.slice(0, 40).map((h) => [h.lat, h.lon]);
  if (pts.length > 1) map.fitBounds(pts, { padding: [30, 30], maxZoom: 13 });
  setTimeout(() => map.invalidateSize(), 50);
}

export function drawCorridors(list, show) {
  lineLayer.clearLayers();
  if (!show) return;
  const max = Math.max(...list.map((c) => c.trips), 1);
  for (const c of list) {
    L.polyline([[c.from_lat, c.from_lon], [c.to_lat, c.to_lon]], {
      color: "#a78bfa", weight: 1.5 + 5 * (c.trips / max), opacity: 0.8,
    }).bindTooltip(`${escapeHtml(c.from)} → ${escapeHtml(c.to)}: ${fmt(c.trips)} trips`).addTo(lineLayer);
  }
}

export function renderLists(hot, corridors, onPick) {
  const top = hot.hotspots.slice(0, 10);
  const max = top[0]?.trips || 1;
  const ol = $("#hotspot-list");
  ol.innerHTML = top.map((h) => `<li data-zone="${h.zone_id}"><span>${escapeHtml(h.name)}</span>
      <span class="n">${fmt(h.trips)} · ${pct(h.share)}</span>
      <span class="bar"><i style="width:${(100 * h.trips) / max}%"></i></span></li>`).join("");
  ol.querySelectorAll("li").forEach((li, i) => li.addEventListener("click", () => onPick(top[i])));

  const cmax = corridors[0]?.trips || 1;
  $("#corridor-list").innerHTML = corridors.slice(0, 6).map((c) => `<li><span>${escapeHtml(c.from)} → ${escapeHtml(c.to)}</span>
      <span class="n">${fmt(c.trips)}</span><span class="bar"><i style="width:${(100 * c.trips) / cmax}%;background:#a78bfa"></i></span></li>`).join("");
}
