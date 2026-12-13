// Weekday x hour heatmap built from plain divs (no library needed).
import { $, DAYS, escapeHtml, fmt } from "./util.js";

const LOW = [24, 32, 51];                     // dark slate
const HIGH = { trips: [255, 194, 14], speed: [45, 212, 191] };

const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
const rgb = (c) => `rgb(${c.join(",")})`;

export function render(data, metric) {
  const cells = new Map(data.cells.map((c) => [`${c.dow}-${c.hour}`, c]));
  const value = (c) => (metric === "trips" ? c.trips : c.avg_speed);
  const vals = data.cells.map(value);
  const max = Math.max(...vals, 1);
  const min = metric === "speed" ? Math.min(...vals, max) : 0;
  const hi = HIGH[metric];

  const el = $("#heatmap");
  let html = '<span></span>';
  for (let h = 0; h < 24; h++) html += `<span class="collab">${h % 3 === 0 ? h : ""}</span>`;
  DAYS.forEach((day, d) => {
    html += `<span class="rowlab">${day}</span>`;
    for (let h = 0; h < 24; h++) {
      const c = cells.get(`${d}-${h}`);
      if (!c) { html += '<span class="cell"></span>'; continue; }
      const t = max === min ? 0 : (value(c) - min) / (max - min);
      const label = `${day} ${String(h).padStart(2, "0")}:00 — ${fmt(c.trips)} trips, ${c.avg_speed} km/h`;
      html += `<span class="cell" style="background:${rgb(mix(LOW, hi, Math.pow(t, 0.8)))}" title="${escapeHtml(label)}"></span>`;
    }
  });
  el.innerHTML = html;
  $(".legend .grad").style.background = `linear-gradient(90deg, ${rgb(LOW)}, ${rgb(hi)})`;
  $("#heat-min").textContent = metric === "trips" ? "0 trips" : `${fmt(min, 1)} km/h`;
  $("#heat-max").textContent = metric === "trips" ? `${fmt(max)} trips` : `${fmt(max, 1)} km/h`;
}
