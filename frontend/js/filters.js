// Filter panel: owns the filter state and turns it into API query parameters.
import { $, $$, DAYS, escapeHtml } from "./util.js";

const FIELDS = ["date_from", "date_to", "hour_from", "hour_to", "min_distance", "max_distance",
  "min_duration", "max_duration", "min_speed", "max_speed", "vendor", "pickup_zone", "rush"];

const PRESETS = {
  morning: { dow: [0, 1, 2, 3, 4], hour_from: 7, hour_to: 9 },
  evening: { dow: [0, 1, 2, 3, 4], hour_from: 16, hour_to: 19 },
  nights: { dow: [5, 6], hour_from: 22, hour_to: 23 },
  long: { min_distance: 10 },
  crawl: { max_speed: 8 },
};

const form = $("#filter-form");
const selected = { dow: new Set(), pax: new Set() };
let onApply = () => {};
let zoneFilter = null;           // {id, kind, name} set by clicking the map

export function params() {
  const p = {};
  for (const name of FIELDS) {
    const v = form.elements[name].value;
    if (v !== "") p[name] = v;
  }
  if (selected.dow.size) p.dow = [...selected.dow].sort().join(",");
  if (selected.pax.size) p.passengers = [...selected.pax].sort().join(",");
  if (zoneFilter) p[zoneFilter.kind === "pickup" ? "pickup_zone" : "dropoff_zone"] = zoneFilter.id;
  return p;
}

function setError(msg) {
  const el = $("#filter-error");
  el.textContent = msg || "";
  el.hidden = !msg;
}

function validate() {
  const g = (n) => form.elements[n].value;
  const num = (n) => (g(n) === "" ? null : Number(g(n)));
  const pairs = [["min_distance", "max_distance", "distance"], ["min_duration", "max_duration", "duration"],
    ["min_speed", "max_speed", "speed"]];
  for (const [lo, hi, label] of pairs) {
    if (num(lo) != null && num(hi) != null && num(lo) > num(hi)) return `Minimum ${label} is larger than the maximum.`;
  }
  if (g("date_from") && g("date_to") && g("date_from") > g("date_to")) return "Start date is after the end date.";
  if (g("hour_from") !== "" && g("hour_to") !== "" && Number(g("hour_from")) > Number(g("hour_to")))
    return "'Hour from' is later than 'Hour to'.";
  return "";
}

function updateCount() {
  const p = params();
  const n = Object.keys(p).length;
  $("#active-count").textContent = n ? `${n} filter${n > 1 ? "s" : ""} active` : "No filters";
}

function renderChips(container, labels, set) {
  container.innerHTML = "";
  labels.forEach(([value, text]) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "chip"; b.textContent = text;
    b.setAttribute("aria-pressed", "false");
    b.addEventListener("click", () => {
      set.has(value) ? set.delete(value) : set.add(value);
      b.classList.toggle("on", set.has(value));
      b.setAttribute("aria-pressed", set.has(value));
      updateCount();
    });
    b.dataset.value = value;
    container.append(b);
  });
}

function syncChips() {
  $$("#dow-chips .chip").forEach((b) => b.classList.toggle("on", selected.dow.has(+b.dataset.value)));
  $$("#pax-chips .chip").forEach((b) => b.classList.toggle("on", selected.pax.has(+b.dataset.value)));
}

export function clearAll() {
  form.reset();
  selected.dow.clear(); selected.pax.clear();
  setZoneFilter(null, false);
  syncChips(); setError(""); updateCount();
}

function applyPreset(name) {
  clearAll();
  const p = PRESETS[name];
  for (const [k, v] of Object.entries(p)) {
    if (k === "dow") v.forEach((d) => selected.dow.add(d));
    else form.elements[k].value = v;
  }
  syncChips(); updateCount();
  submit();
}

export function setZoneFilter(zone, apply = true) {
  zoneFilter = zone;
  let chip = $("#zone-chip");
  if (!zone) { chip?.remove(); } else {
    if (!chip) {
      chip = document.createElement("span");
      chip.id = "zone-chip"; chip.className = "zone-chip";
      $(".actions").prepend(chip);
    }
    chip.innerHTML = `${zone.kind === "pickup" ? "Pickup" : "Drop-off"}: ${escapeHtml(zone.name)}
      <button type="button" aria-label="Remove area filter">✕</button>`;
    chip.querySelector("button").addEventListener("click", () => { setZoneFilter(null); });
  }
  updateCount();
  if (apply) submit();
}

function submit() {
  const err = validate();
  setError(err);
  if (!err) onApply(params());
}

export function init(meta, applyCallback) {
  onApply = applyCallback;
  const hours = (sel, blank) => {
    sel.innerHTML = `<option value="">${blank}</option>` +
      Array.from({ length: 24 }, (_, h) => `<option value="${h}">${String(h).padStart(2, "0")}:00</option>`).join("");
  };
  hours(form.elements.hour_from, "Any"); hours(form.elements.hour_to, "Any");
  form.elements.date_from.min = form.elements.date_to.min = meta.date_min;
  form.elements.date_from.max = form.elements.date_to.max = meta.date_max;
  for (const v of meta.vendors)
    form.elements.vendor.insertAdjacentHTML("beforeend",
      `<option value="${v.vendor_id}">Vendor ${v.vendor_id}</option>`);
  for (const z of meta.landmark_zones)
    form.elements.pickup_zone.insertAdjacentHTML("beforeend",
      `<option value="${z.zone_id}">${escapeHtml(z.name)}</option>`);
  renderChips($("#dow-chips"), DAYS.map((d, i) => [i, d]), selected.dow);
  renderChips($("#pax-chips"), [1, 2, 3, 4, 5, 6].map((n) => [n, String(n)]), selected.pax);

  form.addEventListener("submit", (e) => { e.preventDefault(); submit(); });
  form.addEventListener("input", updateCount);
  $("#reset-filters").addEventListener("click", () => { clearAll(); submit(); });
  $$("[data-preset]").forEach((b) => b.addEventListener("click", () => applyPreset(b.dataset.preset)));
  updateCount();
}
