// Chart.js renderers. Each function takes API data and (re)draws one canvas.
import { DAYS, fmt, hourLabel } from "./util.js";

const C = { accent: "#ffc20e", teal: "#2dd4bf", rose: "#fb7185", violet: "#a78bfa",
  grid: "rgba(147,160,184,.14)", muted: "#93a0b8", text: "#e8ebf2" };

Chart.defaults.color = C.muted;
Chart.defaults.borderColor = C.grid;
Chart.defaults.font.family = 'Inter, "Segoe UI", system-ui, sans-serif';
Chart.defaults.maintainAspectRatio = false;
Chart.defaults.plugins.legend.labels.boxWidth = 12;
Chart.defaults.plugins.tooltip.backgroundColor = "#0b0f17";
Chart.defaults.plugins.tooltip.borderColor = "#243049";
Chart.defaults.plugins.tooltip.borderWidth = 1;
Chart.defaults.plugins.tooltip.padding = 10;

const live = {};
function draw(id, config) {
  live[id]?.destroy();
  live[id] = new Chart(document.getElementById(id), config);
}

const axis = (title, extra = {}) => ({ title: { display: !!title, text: title }, grid: { color: C.grid }, ...extra });

export function hourly(data) {
  draw("chart-hourly", {
    data: {
      labels: data.map((d) => hourLabel(d.hour)),
      datasets: [
        { type: "line", label: "Median speed (km/h)", data: data.map((d) => d.median_speed_kmh),
          borderColor: C.teal, backgroundColor: C.teal, yAxisID: "y1", tension: .35, pointRadius: 3, borderWidth: 2.5 },
        { type: "bar", label: "Trips", data: data.map((d) => d.trips),
          backgroundColor: "rgba(255,194,14,.75)", borderRadius: 3, yAxisID: "y" },
      ],
    },
    options: {
      interaction: { mode: "index", intersect: false },
      scales: {
        x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 12 } },
        y: axis("Trips", { beginAtZero: true }),
        y1: { position: "right", beginAtZero: true, title: { display: true, text: "km/h" }, grid: { display: false } },
      },
    },
  });
}

export function daily(data, lowest) {
  const avg7 = data.map((_, i) => {
    const w = data.slice(Math.max(0, i - 6), i + 1);
    return w.reduce((s, d) => s + d.trips, 0) / w.length;
  });
  draw("chart-daily", {
    type: "line",
    data: {
      labels: data.map((d) => d.date),
      datasets: [
        { label: "Trips per day", data: data.map((d) => d.trips), borderColor: "rgba(255,194,14,.55)",
          backgroundColor: "rgba(255,194,14,.10)", fill: true, borderWidth: 1.5, tension: .15,
          pointRadius: data.map((d) => (d.date === lowest ? 7 : 0)),
          pointBackgroundColor: C.rose, pointBorderColor: C.rose },
        { label: "7-day average", data: avg7, borderColor: C.teal, borderWidth: 2.5, pointRadius: 0, tension: .3 },
      ],
    },
    options: {
      interaction: { mode: "index", intersect: false },
      scales: { x: { grid: { display: false }, ticks: { maxTicksLimit: 9, maxRotation: 0 } },
        y: axis("Trips", { beginAtZero: true }) },
    },
  });
}

export function histogram(h) {
  const color = { distance: C.accent, duration: C.teal, speed: C.violet }[h.metric];
  draw("chart-hist", {
    type: "bar",
    data: { labels: h.labels, datasets: [{ label: "Trips", data: h.counts, backgroundColor: color, borderRadius: 3 }] },
    options: {
      plugins: { legend: { display: false } },
      scales: { x: { title: { display: true, text: h.unit }, grid: { display: false }, ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 14 } },
        y: axis("Trips", { beginAtZero: true }) },
    },
  });
}

export function timeBands(bands) {
  draw("chart-bands", {
    type: "bar",
    data: { labels: bands.map((b) => b.band),
      datasets: [{ data: bands.map((b) => b.trips), backgroundColor: [C.violet, C.accent, C.teal, C.rose, "#60a5fa"], borderRadius: 4 }] },
    options: { plugins: { legend: { display: false },
      tooltip: { callbacks: { afterLabel: (c) => `Avg speed ${bands[c.dataIndex].avg_speed} km/h` } } },
      scales: { x: { grid: { display: false } }, y: axis("", { beginAtZero: true }) } },
  });
}

export function passengers(rowsByVendor, vendors) {
  const counts = [1, 2, 3, 4, 5, 6];
  const colors = { 1: C.accent, 2: C.teal };
  draw("chart-pax", {
    type: "bar",
    data: { labels: counts,
      datasets: vendors.map((v) => ({
        label: `Vendor ${v.vendor_id}`, backgroundColor: colors[v.vendor_id] || C.violet, borderRadius: 3,
        data: counts.map((c) => rowsByVendor.find((r) => r.vendor_id === v.vendor_id && r.count === c)?.trips ?? 0),
      })) },
    options: { scales: { x: { stacked: true, grid: { display: false }, title: { display: true, text: "passengers" } },
      y: axis("", { stacked: true, beginAtZero: true }) } },
  });
}

export function vendors(list) {
  draw("chart-vendor", {
    type: "doughnut",
    data: { labels: list.map((v) => `Vendor ${v.vendor_id}`),
      datasets: [{ data: list.map((v) => v.trips), backgroundColor: [C.accent, C.teal], borderColor: "#121826", borderWidth: 3 }] },
    options: { cutout: "62%", plugins: { tooltip: { callbacks: {
      label: (c) => ` ${fmt(c.parsed)} trips`,
      afterLabel: (c) => `Avg ${list[c.dataIndex].avg_passengers} passengers/trip` } } } },
  });
}

export function quality(reasons) {
  draw("chart-quality", {
    type: "bar",
    data: { labels: reasons.map((r) => r.code.replaceAll("_", " ")),
      datasets: [{ data: reasons.map((r) => r.count), backgroundColor: C.rose, borderRadius: 3 }] },
    options: { indexAxis: "y", plugins: { legend: { display: false },
      tooltip: { callbacks: { afterLabel: (c) => reasons[c.dataIndex].description } } },
      scales: { x: axis("Records excluded", { beginAtZero: true }), y: { grid: { display: false } } } },
  });
}

export { DAYS };
