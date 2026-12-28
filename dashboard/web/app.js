// The page: reads the inputs, asks the Python program for a design and shows the answer. No engineering is calculated here.
import { Scene, heatColour } from "/scene.js";
import { chart, number } from "/charts.js";
import { SECTIONS, describe, symbol, word } from "/names.js";

const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const el = (name, set = {}, ...inside) => { const e = Object.assign(document.createElement(name), set); e.append(...inside); return e; };
const COLD = "#257de0", HOT = "#f47230", DARK = "#3a4250";
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

// ---- the input groups on the left: title, short text beside it, inputs. An input with [lowest, highest, step] also gets a slider
const v = name => state.now[name], place = () => state.info.cities[v("site.city")]?.place || v("site.city"), month = () => MONTHS[v("site.month") - 1] || "";
const SITE = { id: "site", title: "Site and climate", open: true, brief: () => `${place()}, ${month()}`, rows: ["site.ambient_temperature_C"] };
const DEMAND = { id: "demand", title: "Heat demand", open: true, brief: () => `${v("process.heat_load_kW")} kW, ${v("process.feed_inlet_C")} to ${v("process.outlet_C")} °C`,
  rows: [["process.heat_load_kW", 200, 700, 10], ["process.feed_inlet_C", 10, 70, 1], ["process.outlet_C", 60, 85, 1], "process.exchanger_approach_K", "process.operating_start_h", "process.operating_end_h"] };
const COLLECTOR = { id: "collector", title: "Collector", brief: () => v("collector.name"), rows: ["collector.eta0", "collector.a1", "collector.a2", "collector.flow_min_Lh", "collector.flow_max_Lh"] };
const free = ["orientation.tilt", "orientation.azimuth", "orientation.row_pitch_m"];
const GROUPS = {
  new: [SITE, DEMAND, COLLECTOR,
    { id: "geometry", title: "Field geometry", brief: () => { const n = free.filter(k => v(k) !== "auto").length; return n ? `${n} of 3 values fixed` : "Optimized"; },
      rows: [...free, "optimizer.max_series", "land.available_width_m", "land.available_depth_m"] },
    { id: "cost", title: "Economic data", brief: () => `${number(+v("cost.collector_price"))} EGP per collector`, rows: ["cost.collector_price", "cost.land_per_m2", "cost.electricity_per_kWh", "cost.discount_rate", "cost.lifetime_years"] }],
  existing: [{ ...SITE, open: false },
    { id: "existing", title: "Existing field", open: true, brief: () => { const f = state.data?.field; return f ? `${number(f.series)} × ${number(f.parallel)} collectors` : ""; },
      rows: ["series", "parallel_strings", "strings_per_row", "tilt", "azimuth", "row_pitch_m", "flow_kgs", "control"].map(k => `fixed_field.${k}`) },
    DEMAND, COLLECTOR],
};
const PLACES = { "site.albedo": 2 };                                     // decimals in the summary
const STEP = { "collector.eta0": 0.01, "collector.a1": 0.1, "collector.a2": 0.001, "orientation.row_pitch_m": 0.1, "fixed_field.row_pitch_m": 0.1, "fixed_field.flow_kgs": 0.1, "collector.flow_min_Lh": 10, "collector.flow_max_Lh": 10,
  "cost.collector_price": 500, "cost.land_per_m2": 100, "cost.electricity_per_kWh": 0.1, "cost.discount_rate": 0.01, "process.heat_load_kW": 10 };
const FOUND = { "orientation.tilt": d => d.best?.tilt, "orientation.azimuth": d => d.best?.azimuth, "orientation.row_pitch_m": d => d.best?.pitch,
  "site.ambient_temperature_C": d => d.best?.Ta, "fixed_field.series": d => d.field?.series, "fixed_field.parallel_strings": d => d.field?.parallel,
  "fixed_field.strings_per_row": d => d.field?.per_row, "fixed_field.tilt": d => d.field?.tilt, "fixed_field.azimuth": d => d.field?.azimuth,
  "fixed_field.row_pitch_m": d => d.field?.pitch, "fixed_field.flow_kgs": d => d.field?.flow };

const DIGITS = { "orientation.row_pitch_m": 2, "fixed_field.row_pitch_m": 2, "fixed_field.flow_kgs": 2, "site.ambient_temperature_C": 1 };
const found = name => { const x = FOUND[name](state.data || {}); return x == null ? null : (x + 0).toFixed(DIGITS[name] || 0).replace(/^-0$/, "0"); };   // what "auto" gave
const state = { mode: "new", first: {}, now: {}, info: null, data: null, before: null, shown: null, ticket: 0, page: "field", stale: { drawings: true, checks: true } };
let scene = null;

const changes = () => Object.fromEntries(Object.entries(state.now).filter(([k, x]) => x !== state.first[k]));
const say = (t, stop) => { $("#status").textContent = t; $("#status").title = t; $("#status").classList.toggle("stop", !!stop); };
async function ask(path, body) {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
    .catch(() => { throw new Error("The program has stopped. Start it again and open this page anew."); });
  const d = await r.json(); if (!r.ok) throw new Error(d.error); return d;
}
const asked = () => ({ changes: changes(), existing: state.mode === "existing" });

// ---- form
function buildForm() {
  $("#form").replaceChildren(...GROUPS[state.mode].map(g => {
    const rows = el("div", { className: "rows" }); if (g.id === "site") rows.append(...siteRows());
    rows.append(...g.rows.map(r => Array.isArray(r) ? inputRow(...r) : inputRow(r)));
    const box = el("details", { open: !!g.open }, el("summary", {}, el("b", { textContent: g.title }), el("span")), rows);
    box.addEventListener("toggle", () => { g.open = box.open; }); box._group = g; return box;
  }));
  syncForm();
}

function siteRows() {
  const pick = (name, label, choices) => {
    const id = `i-${name}`, s = el("select", { id, onchange: () => set(name, s.value) }, ...choices.map(([value, text]) => el("option", { value, textContent: text })));
    const row = el("div", { className: "row long" }, el("label", { textContent: label, htmlFor: id }), s); row.dataset.name = name; return row;
  };
  const months = el("div", { className: "months" }); months.setAttribute("role", "radiogroup"); months.setAttribute("aria-label", "Design month");
  MONTHS.forEach((m, i) => {
    const b = el("button", { type: "button", onclick: () => set("site.month", String(i + 1)) }, el("span"), el("i"), m[0]);
    b.dataset.month = i + 1; b.setAttribute("role", "radio"); months.append(b);
  });
  return [pick("site.city", "City", Object.entries(state.info.cities).map(([k, c]) => [k, c.place])), el("p", { className: "info", id: "siteinfo" }),
    pick("site.month", "Design month", MONTHS.map((m, i) => [String(i + 1), m])), el("p", { className: "info", textContent: "Global horizontal irradiation, kWh/m² per day" }), months];
}

function inputRow(name, low, high, step) {
  const id = `i-${name}`, about = state.info.inputs.find(i => i.name === name), [label, sym, unit] = describe(name), row = el("div", { className: "row" }); row.dataset.name = name;
  const lab = el("label", { textContent: label, htmlFor: id, title: about?.note || label });
  if (about?.choices) {
    const s = el("select", { id, onchange: () => set(name, s.value) }, ...about.choices.map(c => el("option", { value: c, textContent: word(c) })));
    row.classList.add("pick"); row.append(lab, s); return row;
  }
  row.append(lab, sym ? symbol(sym) : el("span"));
  if (name in FOUND) {
    const tick = el("input", { type: "checkbox", onchange: () => set(name, tick.checked ? "auto" : found(name) ?? "auto") });
    row.classList.add("free"); row.append(el("label", { className: "auto", title: "The program finds this value" }, tick, "auto"));
  }
  const t = el("input", { id, type: "text", inputMode: "decimal" });
  t.addEventListener("change", () => set(name, t.value.trim()));
  t.addEventListener("keydown", e => {
    const way = { ArrowUp: 1, ArrowDown: -1 }[e.key];
    if (e.key === "Enter") { e.preventDefault(); set(name, t.value.trim()); }
    else if (way && t.value.trim() !== "" && isFinite(t.value)) { e.preventDefault(); t.value = String(+(+t.value + way * (STEP[name] || 1)).toFixed(4)); set(name, t.value, true); }
  });
  row.append(t, el("span", { className: "unit", textContent: unit === "–" ? "" : unit }));
  if (step) {
    const s = el("input", { type: "range", min: low, max: high, step, ariaLabel: label });
    s.addEventListener("input", () => { t.value = String(+(+s.value).toFixed(4)); paint(s); set(name, t.value, true); });
    row.append(s);
  }
  return row;
}
const paint = s => s.style.setProperty("--p", `${(s.value - s.min) / (s.max - s.min) * 100}%`);

function syncForm() {
  const c = state.info.cities[v("site.city")], sun = c?.sun, now = +v("site.month");
  if (sun) {
    const top = Math.max(...Object.values(state.info.cities).flatMap(x => x.sun));
    $$(".months button").forEach((b, i) => {
      b.setAttribute("aria-checked", i + 1 === now); b.title = `${MONTHS[i]}: ${sun[i].toFixed(1)} kWh/m² per day`; b.setAttribute("aria-label", b.title);
      b.children[0].textContent = sun[i].toFixed(1); b.children[1].style.height = `${sun[i] / top * 47}px`;
    });
    $("#siteinfo").textContent = `Latitude ${c.lat.toFixed(2)}° N, longitude ${c.lon.toFixed(2)}° E`;
    const years = c.source.match(/mean of (\d+)-(\d+)/);
    $("#source").textContent = v("site.irradiance_model") === "nasa" ? `Weather data: NASA POWER${years ? `, mean of ${years[1]}–${years[2]}` : ""}` : "Weather data: clear-sky model"; $("#source").title = c.source;
  }
  for (const row of $$("#form .row")) {
    const name = row.dataset.name, x = v(name), field = row.querySelector("input[type=text], select"), tick = row.querySelector("input[type=checkbox]"), s = row.querySelector("input[type=range]");
    row.classList.toggle("changed", x !== state.first[name]);
    if (tick) {
      tick.checked = x === "auto"; row.classList.toggle("found", x === "auto"); if (document.activeElement !== field) field.value = x === "auto" ? found(name) ?? "auto" : x;
    } else if (document.activeElement !== field || field.tagName === "SELECT") field.value = x;
    if (s && document.activeElement !== s) { s.value = x; } if (s) paint(s);
  }
  for (const box of $$("#form details")) { box.querySelector("summary span").textContent = box._group.brief(); box.classList.toggle("changed", !!box.querySelector(".row.changed")); }
  const n = Object.keys(changes()).length; $("#reset").disabled = !n; $("#modified").textContent = n ? `${n} input${n > 1 ? "s" : ""} changed from the base case` : "Base case";
  $("#case").textContent = `${place()}, ${month()}: ${v("process.heat_load_kW")} kW of heat from ${v("process.feed_inlet_C")} to ${v("process.outlet_C")} °C`;
}

let wait = 0;
function set(name, value, sliding) {
  if (state.now[name] === value) return;
  if (event?.type !== "input" && name in FOUND && state.now[name] === "auto" && value === found(name) && document.activeElement?.type === "text") return;   // only looked at
  state.now[name] = value === "" ? state.first[name] : value;
  syncForm(); clearTimeout(wait); wait = setTimeout(update, sliding ? 90 : 0);
}

// ---- ask for a new result; an older answer that arrives late is ignored
let running = false, again = false;
async function update() {
  if (running) { again = true; return; }
  running = true;
  const ticket = ++state.ticket, body = asked(), start = performance.now(), settled = start - (state.asked || 0) > 1500; state.asked = start; say("Calculating"); $("#results").classList.add("busy");
  state.stale = { drawings: true, checks: true };
  try {
    const d = await ask(body.existing ? "/api/evaluate" : "/api/design", body);
    if (ticket === state.ticket) { if (state.data && state.data.existing !== body.existing) state.before = null; else if (settled) state.before = state.data; state.data = { ...d, existing: body.existing }; state.problem = null; }
    $("#took").textContent = `Calculated in ${((performance.now() - start) / 1000).toFixed(1)} s`;
  } catch (e) { state.problem = e.message; }
  running = false; $("#results").classList.remove("busy");
  if (again) { again = false; return update(); }
  show();
}

const outcome = d => d.existing ? "Existing field evaluated" : d.best ? "Optimal design found" : "No feasible design";
function show() {
  const d = state.data; syncForm();
  for (const row of $$("#form .row")) { const bad = !!state.problem?.includes(row.dataset.name); row.classList.toggle("wrong", bad); if (bad) row.closest("details").open = true; }
  $$("#form details").forEach(b => b.classList.toggle("wrong", !!b.querySelector(".row.wrong")));
  for (const s of [".view", "#string"]) $(s).classList.toggle("old", !!state.problem);      // the last field stays, but dimmed
  if (state.problem) { say(state.problem.startsWith("The program") ? "Program stopped" : "Input error", true); results(null, state.problem); if (["summary", "year", "alternatives"].includes(state.page)) open("field"); return; }
  state.shown = null; $("#showing").hidden = true;
  const field = d.best || d.field;
  results(d); say(outcome(d), !field);
  strip(field, d);
  $$(".sunbar, .cameras").forEach(x => { x.hidden = !field || (!scene && x.matches(".cameras")); });
  if (scene) {
    if (field) scene.show(field, d.case); else { play(false); scene.land(d.case); }
    $("#heat").parentElement.hidden = !field?.temperatures;
  }
  sunDays(); moveSun();
  if (state.page !== "field") open(state.page);
}
const press = name => $$("[data-look]").forEach(b => b.setAttribute("aria-pressed", b.dataset.look === name));

// ---- results on the right
const plain = t => {                                                     // messages of the program in the words of this page
  const s = t.replace(/\b[a-z_]+\.[A-Za-z][A-Za-z0-9_]*\b/g, n => n in state.now ? describe(n)[0] : n)
    .replace(/(\d) C\b/g, "$1 °C").replace(/m2\b/g, "m²").replace(/\b\d{4,}(?= m²)/g, n => number(+n)).replace(/m3\b/g, "m³").replace(/(\d) deg\b/g, "$1°").replace("[fixed_field]", "“Existing field”").replace(/(\d) x (\d)/g, "$1 × $2");
  return s[0].toUpperCase() + s.slice(1) + (/[.!?]$/.test(s) ? "" : ".");
};
const million = x => number(x / 1e6, 2), MWh = x => number(x / 1000);
// title, then: name, symbol, unit, value of (field f, answer d, performance p), how it is written
const RESULTS = [
  ["Field arrangement", ["Collectors", "N", "", f => f.collectors, number], ["Series × parallel", "N_s × N_p", "", f => `${number(f.series)} × ${number(f.parallel)}`],
    ["Rows × strings per row", "R × n_r", "", f => `${number(f.rows)} × ${number(f.per_row)}`], ["Tilt", "β", "°", f => f.tilt, number], ["Azimuth (west +)", "γ", "°", f => f.azimuth + 0, number],
    ["Row spacing", "D", "m", f => f.pitch, x => number(x, 2)], ["Land area", "A_land", "m²", f => f.land_m2, number]],
  ["Design condition", ["Heat delivered", "Q̇_field", "kW", f => f.heat_W && f.heat_W / 1000, number], ["Field efficiency", "η_field", "%", f => f.eta_field && f.eta_field * 100, x => number(x, 1)],
    ["Total flow", "ṁ_total", "kg/s", f => f.flow, x => number(x, 2)], ["Flow in a string", "V̇_string", "L/h", f => f.flow_Lh, number],
    ["Pressure drop", "Δp", "kPa", f => f.dp && f.dp / 1000, x => number(x, 1)], ["Pumping power", "Ẇ_pump", "W", f => f.pump_W, number]],
  ["Annual performance", ["Solar fraction", "SF", "%", (f, d, p) => p && p.total.solar_fraction * 100, number], ["Solar heat used", "Q_year", "MWh", (f, d, p) => p?.total.used, MWh],
    ["Unmet demand", "", "MWh", (f, d, p) => p?.total.unmet, MWh], ["Surplus heat", "", "MWh", (f, d, p) => p?.total.surplus, MWh]],
  ["Cost", ["Investment", "C", "million EGP", f => f.capex, million], ["Annual cost", "Z", "million EGP", f => f.cost_year, million], ["Levelized cost of heat", "LCOH", "EGP/kWh", (f, d, p) => p?.heat_cost, x => number(x, 2)]],
];
function results(d, problem) {
  const box = $("#results"), notes = $("#notes"); box.replaceChildren(); notes.hidden = true; box.classList.toggle("none", !!problem || !(d.best || d.field));
  const warn = (title, list) => { if (list.length) box.append(el("div", { className: "notes" }, el("b", { textContent: title }), ...list.map(t => el("p", { textContent: plain(t) })))); };
  if (problem) { box.append(el("h2", { textContent: problem.startsWith("The program has stopped") ? "Program stopped" : "Input error" }), el("p", { className: "lead", textContent: "The last valid field is shown dimmed." })); warn("Message", [problem]); return; }
  const f = d.best || d.field;
  if (!f) { box.append(el("h2", { textContent: "No feasible design" }), el("p", { className: "lead", textContent: "No arrangement meets all constraints. The view shows the available land." })); warn("Reason", d.warnings.filter(w => w !== "NO FEASIBLE DESIGN")); return; }
  const old = state.before && (state.before.best || state.before.field), p = d.performance, q = state.before?.performance;
  box.append(el("h2", { textContent: d.best ? "Selected design" : "Existing field" }), el("p", { className: "lead", textContent: d.best ? "Feasible field with the lowest annual cost" : `${word(v("fixed_field.control"))} pump` }));
  const body = el("tbody");
  for (const [title, ...lines] of RESULTS) {
    const rows = lines.map(([name, sym, unit, get, write = String]) => {
      const x = get(f, d, p); if (x == null || Number.isNaN(x)) return null;
      const w = old ? get(old, state.before, q) : null, a = write(x), b = w == null ? a : write(w);
      return el("tr", {}, el("td", { textContent: name }), el("td", {}, sym ? symbol(sym) : ""), el("td", {}, a, ...(a === b ? [] : [el("small", { textContent: `before ${b}` })])), el("td", { textContent: unit }));
    }).filter(Boolean);
    if (!rows.length) continue;
    const head = el("td", { textContent: title }); head.colSpan = 4; body.append(el("tr", { className: "group" }, head), ...rows);
  }
  box.append(el("table", {}, body));
  const list = [...new Set([...d.warnings, ...(p?.warnings || [])])]; warn(list.length > 1 ? "Notes" : "Note", list);
  if (list.length) { notes.hidden = false; notes.textContent = `${list.length} note${list.length > 1 ? "s" : ""}`; }
}

function strip(f, d) {
  const box = $("#string"), T = f?.temperatures; box.hidden = !T; if (!T) return;
  const a = T[0], b = T[T.length - 1], first = (text, sym, unit) => el("td", {}, `${text} `, symbol(sym), ` ${unit}`);
  const cells = f.efficiencies.map((e, i) => { const c = heatColour(((T[i] + T[i + 1]) / 2 - a) / Math.max(1, b - a)), cell = el("td", { className: "warm", textContent: number(T[i + 1], 1) }); cell.style.background = `rgb(${c.map(x => Math.round(x * 255))})`; return cell; });
  box.replaceChildren(el("table", {}, el("thead", {}, el("tr", {}, el("th", { textContent: `Series string, inlet ${number(a, 1)} °C` }), ...f.efficiencies.map((_, i) => el("th", { textContent: i + 1 })))),
    el("tbody", {}, el("tr", {}, first("Outlet temperature", "T_o,k", "(°C)"), ...cells), el("tr", {}, first("Collector efficiency", "η_k", "(%)"), ...f.efficiencies.map(e => el("td", { textContent: number(e * 100, 1) }))))));
}

// ---- sun and time in the 3D view
function sunDays() {
  const s = $("#sunday"), d = state.data; if (!d?.sun) return;
  const now = +d.case.month - 1, keep = s.dataset.touched && s.value !== "" ? s.value : String(now);
  s.replaceChildren(...MONTHS.map((m, i) => el("option", { value: i, textContent: i === now ? `${m} (design month)` : m })), el("option", { value: 12, textContent: `${d.sun.check} (shading criterion)` }));
  s.value = keep;
}
const between = (list, i) => { const k = Math.min(list.length - 2, Math.floor(i)); return list[k] + (list[k + 1] - list[k]) * (i - k); };
function moveSun() {
  const d = state.data; if (!d?.sun) return;
  const day = +$("#sunday").value, t = +$("#hour").value, path = d.sun.days[day], i = (t - d.sun.hours[0]) / (d.sun.hours[1] - d.sun.hours[0]);
  const altitude = between(path.altitude, i), azimuth = between(path.azimuth, i), f = state.shown || d.best || d.field; paint($("#hour"));
  scene?.setSun(altitude, azimuth, { ...path, hours: d.sun.hours });
  if (!f) return;
  const minutes = Math.round(t * 60), up = altitude > 0, shade = up && f.rows > 1 ? between(f.shade[day], i) * 100 : 0;
  const read = [["Solar time", `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}`], ["Solar altitude", up ? `${number(altitude)}°` : "below horizon"], ["Solar azimuth", up ? `${number(Math.round(azimuth) + 0)}°` : "–"],
    ["Row shading", !up ? "–" : shade > 0.05 && shade < 1 ? "under 1 %" : `${number(shade)} %`]];
  if (day < 12 && !state.shown && d.performance) {
    const h = d.performance.days[day], k = Math.min(23, Math.floor(t)), on = h.heat[k] > 0;
    read.push(["Field heat", on ? `${number(h.heat[k])} kW` : "off"], [h.surplus[k] > 0.5 ? "Outlet, cooler off" : "Outlet water", on ? `${number(h.t_out[k])} °C` : "–"]);
  }
  $("#sunread").replaceChildren(...read.map(([a, b]) => el("div", {}, el("dt", { textContent: a }), el("dd", { textContent: b }))));
}
let playing = 0;
function play(on) {
  cancelAnimationFrame(playing); playing = 0; $("#play").textContent = on ? "Stop" : "Run day"; if (!on) return;
  const s = $("#hour"); let last = performance.now(); if (+s.value >= 18.9) s.value = s.min; let t = +s.value;
  const step = now => { t += (now - last) / 1000 * 1.3; last = now; s.value = t; moveSun(); if (t >= +s.max) return play(false); playing = requestAnimationFrame(step); };
  playing = requestAnimationFrame(step);
}

// ---- other pages
function open(page) {
  state.page = page;
  $$("nav button").forEach(b => b.setAttribute("aria-selected", b.dataset.page === page));
  $$(".page").forEach(p => { p.hidden = p.id !== page; });
  ({ summary, year, alternatives, drawings, study, checks, all })[page]?.();
}

// a table of the summary: title, heads as [text, class], rows of cells (text or element), number of total rows at the end
function sheet(title, heads, rows, totals = 0, note) {
  const box = el("section", {}, el("h3", { textContent: title }), el("table", {}, el("thead", {}, el("tr", {}, ...heads.map(([t, c]) => el("th", { textContent: t, className: c || "" })))),
    el("tbody", {}, ...rows.map((r, i) => el("tr", { className: i >= rows.length - totals ? "total" : "" }, ...r.map((x, k) => el("td", { className: heads[k][1] || "" }, x ?? "")))))));
  if (note) box.append(el("p", { className: "note", textContent: note })); return box;
}
function summary() {
  const d = state.data, f = d?.best || d?.field, box = $("#sheet"), p = d?.performance;
  $("#summaryline").textContent = f ? `${place()}, ${month()}. ${outcome(d)}.` : "No feasible design. Change an input on the left."; $("#print").hidden = !f; if (!f) return box.replaceChildren();
  const S = t => t ? symbol(t) : "", four = [["Quantity"], ["Symbol", "sy"], ["Value"], ["Unit", "u"]];
  const given = name => { const [label, sym, unit] = describe(name), x = v(name); return [label, S(sym), x === "auto" ? found(name) ?? "auto" : isFinite(x) && x !== "" ? number(+x, PLACES[name] ?? (String(+x).split(".")[1] || "").length) : word(x), unit === "–" ? "" : unit]; };
  const inputs = sheet("Design inputs", four, [["City", "", place(), ""], ["Design month", "", month(), ""], ...["process.heat_load_kW", "process.feed_inlet_C", "process.outlet_C", "process.exchanger_approach_K"].map(given),
    ["Operating hours", "", `${v("process.operating_start_h")} to ${v("process.operating_end_h")}`, "h"], ["Collector", "", v("collector.name"), ""],
    ...["collector.eta0", "collector.a1", "collector.a2", "collector.area_m2", "site.albedo", "site.soiling_factor"].map(given)]);
  const field = [["Collectors", S("N"), number(f.collectors), ""], ["Series × parallel", S("N_s × N_p"), `${number(f.series)} × ${number(f.parallel)}`, ""], ["Rows × strings per row", S("R × n_r"), `${number(f.rows)} × ${number(f.per_row)}`, ""],
    ["Tilt", S("β"), number(f.tilt), "°"], ["Azimuth, west positive", S("γ"), number(f.azimuth + 0), "°"], ["Row spacing", S("D"), number(f.pitch, 2), "m"], ["Collector area (gross)", "", number(f.area_m2), "m²"],
    ["Land with margins", S("A_land"), `${number(f.site_width, 1)} × ${number(f.site_depth, 1)} = ${number(f.land_m2)}`, "m²"], ["Total flow", S("ṁ_total"), number(f.flow, 2), "kg/s"]];
  if (d.best) field.push(["Flow in a string", S("V̇_string"), number(f.flow_Lh), "L/h"], ["Heat delivered", S("Q̇_field"), number(f.heat_W / 1000), "kW"], ["Efficiency of the collectors", "", number(f.eta_collector * 100, 1), "%"], ["Efficiency of the field", S("η_field"), number(f.eta_field * 100, 1), "%"],
    ["Collector loop", "", `${number(+v("process.feed_inlet_C") + +v("process.exchanger_approach_K"))} to ${number(+v("process.outlet_C") + +v("process.exchanger_approach_K"))}`, "°C"], ["Pressure drop", S("Δp"), number(f.dp / 1000, 1), "kPa"], ["Pumping power", S("Ẇ_pump"), number(f.pump_W), "W"],
    ["Pump", "", `${number(f.pumps)} × ${v("pump.name")}`, ""], ["Cooler capacity", "", number(f.cooler_W / 1000), "kW"], ["Main pipes, row pipes", "", `DN ${number(f.DN_main)}, DN ${number(f.DN_row)}`, ""]);
  const left = el("div", {}, inputs), right = el("div", {}, sheet(d.best ? "Selected design" : "Existing field", four, field));
  if (d.best) {
    const cost = Object.entries(d.costs), k = d.terms.k;
    left.append(sheet("Investment", [["Item"], ["Cost (EGP)"], ["Share"]], [...cost.map(([n, x]) => [n, number(x), `${number(100 * x / f.capex)} %`]), ["Total", number(f.capex), "100 %"]], 1, "Except for land, string valves and the pump, the prices are assumed until a quotation is received."),
      sheet("Pressure drop", [["Part of the circuit"], ["kPa"]], [["Heat exchanger and balancing valve", f.dp_fixed], ["Main pipes and fittings", f.dp_main], ["Headers", f.dp_header], ["Row pipes", f.dp_row], ["String connections", f.dp_connection], [`${number(f.series)} collectors in series`, f.dp_collectors], ["Total", f.dp]].map(([n, x]) => [n, number(x / 1000, 1)]), 1));
    right.append(sheet("Bounds and constraints", [["Quantity"], ["Symbol", "sy"], ["Limit"], ["Optimum"], ["Unit", "l"], ["Status", "l"]], d.limits.map(([n, s, limit, x, unit, status]) => [n, S(s), limit.replace("-", "−"), x.replace("-", "−"), unit, status])),
      sheet("Annual cost", [["Contribution"], ["Term", "sy"], ["Unit cost (EGP)"], ["Quantity"], ["Million EGP"]], [["Collectors", S("z_N N"), number(k.collector), number(f.collectors), number(d.terms.collectors / 1e6, 3)], ["Land", S("z_A A_land"), number(k.land), `${number(f.land_m2)} m²`, number(d.terms.land / 1e6, 3)],
        ["Pumping power", S("z_W Ẇ_pump"), number(k.pump, 1), `${number(f.pump_W)} W`, number(d.terms.pump / 1e6, 3)], ["Valves, pipes and equipment", S("Z_rest"), "–", "–", number(d.terms.rest / 1e6, 3)], ["Total annual cost", S("Z"), "", "", number(f.cost_year / 1e6, 3)]], 1));
  }
  if (p) {
    const t = p.total, rows = [["Heat demand", S("Q_demand"), MWh(t.demand), "MWh"], ["Solar heat used", S("Q_year"), MWh(t.used), "MWh"], ["Unmet demand", "", MWh(t.unmet), "MWh"], ["Surplus heat", "", MWh(t.surplus), "MWh"], ["Pump energy", S("E_pump"), number(t.pump), "kWh"], ["Solar fraction", S("SF"), number(t.solar_fraction * 100), "%"]];
    if (p.heat_cost != null) rows.push(["Capital recovery factor", S("CRF"), number(d.crf, 4), ""], ["Levelized cost of heat", S("LCOH"), number(p.heat_cost, 2), "EGP/kWh"]);
    (d.best ? right : left).append(sheet("Annual performance", four, rows));
  }
  box.replaceChildren(left, right);
}

function year() {
  const p = state.data?.performance;
  if (!p) { $("#yearline").textContent = "No feasible design. Change an input on the left."; $("#balance").replaceChildren(); $$(".chart").forEach(c => { c._draw = () => c.replaceChildren(); c._draw(); }); return; }
  const c = state.data.case, A = +$("#monthA").value, B = +$("#monthB").value, hours = [...Array(24).keys()].map(h => `${h}:00`), t = p.total;
  $("#yearline").textContent = `Solar fraction ${number(t.solar_fraction * 100)} %, pump energy ${number(t.pump)} kWh per year`;
  const two = (key, f = 1) => [[A, HOT], [B, COLD]].map(([m, colour]) => ({ name: MONTHS[m], colour, values: p.days[m][key].map(x => x == null ? null : x * f) }));
  const day = { labels: hours, every: 6, heading: i => `${i}:00 to ${i + 1}:00` };
  chart($("#cG"), { ...day, title: "Irradiance on the collectors", unit: "W/m²", series: two("G") });
  chart($("#cT"), { ...day, title: "Ambient temperature", unit: "°C", digits: 1, series: two("t_amb") });
  chart($("#cO"), { ...day, title: "Outlet water, cooler off", unit: "°C", digits: 1, series: two("t_out"), target: c.outlet, from: Math.min(50, Math.floor(c.inlet / 10) * 10) });
  chart($("#cE"), { ...day, title: "Field efficiency", unit: "%", digits: 1, series: two("eta", 100) });
  const heat = d => [{ name: "Solar heat used", colour: COLD, values: d.used }, { name: "Unmet demand", colour: HOT, values: d.unmet, hollow: true }, { name: "Surplus heat", colour: DARK, values: d.surplus }];
  const top = Math.max(...[A, B].flatMap(m => p.days[m].used.map((x, i) => x + p.days[m].unmet[i] + p.days[m].surplus[i])));
  for (const [box, m] of [["#cA", A], ["#cB", B]]) chart($(box), { ...day, every: 3, bars: true, to: top, title: `Heat on the mean day of ${MONTHS[m]}`, unit: "kW", note: `unmet ${number(p.days[m].unmet.reduce((a, b) => a + b, 0))} kWh`, series: heat(p.days[m]) });
  const M = k => p.months.map(m => m[k] / 1000);
  chart($("#cY"), { labels: MONTHS.map(m => m.slice(0, 3)), heading: i => MONTHS[i], bars: true, title: "Monthly heat", unit: "MWh", digits: 1, series: heat({ used: M("used"), unmet: M("unmet"), surplus: M("surplus") }) });
  const line = (name, m) => [name, ...["demand", "used", "unmet", "surplus"].map(k => number(m[k] / 1000, 1)), `${number(m.eta * 100, 1)} %`];
  $("#balance").replaceChildren(sheet("Monthly heat balance (MWh)", [["Month"], ["Demand"], ["Solar used"], ["Unmet"], ["Surplus"], ["Efficiency"]], [...p.months.map((m, i) => line(MONTHS[i], m)), line("Year", t)], 1));
}

function alternatives() {
  const box = $("#table"), d = state.data;
  if (!d?.table?.length) { box.replaceChildren(el("p", { textContent: d?.existing ? "An existing field has no alternatives. Choose “New field” on the left." : "No feasible design. Change an input on the left." })); return; }
  const cols = [["Arrangement"], ["N_s × N_p", a => `${a.series} × ${a.parallel}`], ["N", a => number(a.collectors)], ["Tilt (°)", a => number(a.tilt)], ["Row spacing (m)", a => number(a.pitch, 2)],
    ["Land (m²)", a => number(a.land_m2)], ["Pump (W)", a => number(a.pump_W)], ["Flow per string (L/h)", a => number(a.flow_Lh)], ["C (million EGP)", a => million(a.capex)], ["Z (million EGP/year)", a => number(a.cost_year / 1e6, 3)]];
  const best = d.best, body = el("tbody"), wide = (text, className) => { const c = el("td", { textContent: text }); c.colSpan = cols.length; return el("tr", { className }, c); };
  const series = d.table.filter(a => / in series/.test(a.label)), other = d.table.filter(a => !series.includes(a) && a.label !== "lowest cost per year");    // the selected field is already in the first part
  const row = a => {
    if (!a.feasible) return wide(plain(a.label), "off");
    const chosen = a.series === best.series && a.parallel === best.parallel && a.tilt === best.tilt && a.per_row === best.per_row, name = a.label.replace("best with ", "").replace(/^./, c => c.toUpperCase());
    return el("tr", { className: `go${chosen ? " selected" : ""}`, onclick: () => showOther(a) }, el("td", {}, el("button", { type: "button", textContent: name + (chosen ? " (selected)" : "") })), ...cols.slice(1).map(c => el("td", { textContent: c[1](a) })));
  };
  body.append(wide("Lowest annual cost for each number of collectors in series", "group"), ...series.map(row)); if (other.length) body.append(wide("Lowest value of one other quantity", "group"), ...other.map(row));
  const head = t => { const m = t.match(/^(N_s × N_p|N|C|Z)(.*)$/); return el("th", {}, ...(m ? [symbol(m[1]), m[2]] : [t])); };
  box.replaceChildren(el("table", {}, el("thead", {}, el("tr", {}, ...cols.map(c => head(c[0])))), body));
}
function showOther(a) {
  open("field"); state.shown = a; strip(a, state.data);
  $("#showing").hidden = false; $("#showing span").textContent = `Alternative shown: ${number(a.series)} × ${number(a.parallel)} = ${number(a.collectors)} collectors.`;
  scene?.show(a, state.data.case); moveSun();
}

function gallery(page, group, figures) {
  const list = $(`#${page} .list`), fig = $(`#${page} figure`), keep = list.dataset.name, stamp = Date.now();
  const buttons = figures.map(f => {
    const b = el("button", { type: "button", textContent: f.title, onclick: () => {
      list.dataset.name = f.name; buttons.forEach(x => x.setAttribute("aria-selected", x === b));
      fig.replaceChildren(el("img", { src: `/api/figure?group=${group}&name=${f.name}&t=${stamp}`, alt: f.title }));
    } }); b.setAttribute("role", "option"); b.dataset.name = f.name; return b;
  });
  list.replaceChildren(...buttons); (buttons.find(b => b.dataset.name === keep) || buttons[0])?.click();
}
async function drawings() {
  if (!state.stale.drawings) return;
  state.stale.drawings = false; say("Preparing the drawings");
  try { gallery("drawings", "design", (await ask("/api/drawings", asked())).figures); say("Drawings ready"); }
  catch (e) { say(plain(e.message), true); state.stale.drawings = true; }
}

const pairs = o => JSON.stringify(Object.entries(o).sort());
async function study() {
  const s = await ask("/api/progress"), same = pairs(JSON.parse(s.key || "{}")) === pairs(changes());
  const ready = s.figures.length > 0, start = $("#study .start"); start.hidden = ready && !s.running; $("#run").disabled = s.running; $("#bar").hidden = !s.running;
  $("#study .list").hidden = $("#study figure").hidden = !ready || s.running;
  if (s.error) $("#step").textContent = plain(s.error);
  if (ready && !s.running) {
    if ($("#study").dataset.key !== s.key || !$("#study .list").children.length) { $("#study").dataset.key = s.key; gallery("study", "study", s.figures); }
    $("#study .list .main")?.remove();
    if (!same) $("#study .list").prepend(el("button", { type: "button", className: "main", textContent: "Run study with the new inputs", onclick: run }));
  }
  if (s.running) follow();
}
async function run() { try { $("#step").textContent = ""; $("#study").dataset.key = ""; await ask("/api/study", asked()); study(); } catch (e) { $("#step").textContent = plain(e.message); } }
let watching = 0;
function follow() {
  clearTimeout(watching);
  watching = setTimeout(async () => {
    const s = await ask("/api/progress"); $("#bar").value = s.done / s.total; $("#step").textContent = s.running ? `Study ${s.done} of ${s.total}: ${s.text}` : (s.error ? plain(s.error) : "");
    if (s.running) follow(); else { say(s.error ? "Parametric study stopped" : "Parametric study finished", !!s.error); if (state.page === "study") study(); }
  }, 300);
}

const UNITS = { C: "°C", deg: "°", "W/m2": "W/m²", "kWh/m2 day": "kWh/m² per day" };
const rich = t => t.replace("Tm-Ta", "T_m − T_a").replace(/\bTm\b/, "T_m").replace("a2", "a_2").replace("dp x V", "Δp × V̇").replace(/(\d) C\b/g, "$1 °C").split(/(T_m|T_a|I_C|a_2|Δp|V̇|\bD\b)/).filter(Boolean).map((x, i) => /^(T_m|T_a|I_C|a_2|Δp|V̇|D)$/.test(x) ? symbol(x) : x);
async function checks() {
  if (!state.stale.checks) return; state.stale.checks = false; $("#checkline").textContent = "Calculating";
  try {
    const { rows } = await ask("/api/validate", asked()), ok = rows.filter(r => r.ok).length, body = el("tbody"); let group = null;
    $("#checkline").textContent = `${ok} of ${rows.length} checks passed. The references are hand calculations, the collector certificate and published examples.`;
    const short = x => Math.abs(x) >= 1000 ? number(x) : String(+x.toPrecision(4)).replace("-", "−");
    for (const r of rows) {
      if (r.group !== group) { group = r.group; const c = el("td", { textContent: group }); c.colSpan = 6; body.append(el("tr", { className: "group" }, c)); }
      body.append(el("tr", {}, el("td", {}, ...rich(r.name)), el("td", { textContent: short(r.hand) }), el("td", { textContent: short(r.program) }), el("td", { className: "l", textContent: UNITS[r.unit] || r.unit }), el("td", { textContent: `${+(r.limit * 100).toPrecision(3)} %` }), el("td", { className: `l${r.ok ? "" : " fail"}`, textContent: r.ok ? "Passed" : "Failed" })));
    }
    $("#checktable").replaceChildren(el("table", {}, el("thead", {}, el("tr", {}, ...["Check", "Reference", "Program", "Unit", "Tolerance", "Status"].map((t, i) => el("th", { textContent: t, className: i === 3 || i === 5 ? "l" : "" })))), body));
  } catch (e) { $("#checkline").textContent = plain(e.message); state.stale.checks = true; }
}

function all() {
  if (document.activeElement?.closest?.("#groups")) return;
  const words = $("#find").value.trim().toLowerCase(), body = el("tbody"); let last = null;
  for (const i of state.info.inputs) {
    const g = i.name.split(".")[0], [label, sym, unit] = describe(i.name), title = SECTIONS[g] || g;
    if (words && !`${title} ${label} ${i.name} ${i.note}`.toLowerCase().includes(words)) continue;
    if (g !== last) { last = g; const c = el("td", { textContent: title }); c.colSpan = 5; body.append(el("tr", { className: "group" }, c)); }
    const id = `a-${i.name}`, field = i.choices ? el("select", { id }, ...i.choices.map(c => el("option", { value: c, textContent: state.info.cities[c]?.place || word(c) }))) : el("input", { id, type: "text" });
    field.value = v(i.name);
    const row = el("tr", {}, el("td", {}, el("label", { textContent: label, htmlFor: id, title: i.name })), el("td", {}, sym ? symbol(sym) : ""), el("td", {}, field), el("td", { textContent: unit === "–" ? "" : unit }), el("td", { textContent: i.note && plain(i.note) }));
    const mark = () => { row.classList.toggle("changed", v(i.name) !== state.first[i.name]); row.classList.toggle("wrong", !!state.problem?.includes(i.name)); }; mark();
    field.addEventListener("change", () => { set(i.name, field.value.trim()); field.value = v(i.name); mark(); }); body.append(row);
  }
  $("#groups").replaceChildren(body.children.length ? el("table", {}, el("thead", {}, el("tr", {}, ...["Input", "Symbol", "Value", "Unit", "Note"].map(t => el("th", { textContent: t })))), body) : el("p", { textContent: "No input matches this search." }));
}

// ---- start
async function start() {
  if (location.hash === "#window" && innerWidth < 1300 && screen.availWidth > innerWidth) {      // the own window opens large
    const w = Math.min(1560, screen.availWidth - 40), h = Math.min(980, screen.availHeight - 20);
    resizeTo(w, h); moveTo((screen.availWidth - w) / 2, (screen.availHeight - h) / 2);
  }
  new EventSource("/api/open");                                        // the program stops when this page is closed
  state.info = await ask("/api/inputs");
  for (const i of state.info.inputs) state.first[i.name] = state.now[i.name] = i.value;
  for (const [s, key] of [["#monthA", "summer_month"], ["#monthB", "winter_month"]]) {
    $(s).append(...MONTHS.map((t, i) => el("option", { value: i, textContent: t }))); $(s).value = +state.first[`fixed_field.${key}`] - 1; $(s).onchange = year;
  }
  try { scene = new Scene($("#gl"), $("#overlay"), () => press("")); }
  catch (e) { console.warn(e); $("#no3d").hidden = false; $("#turn").hidden = true; $$(".cameras, .layer").forEach(x => { x.hidden = true; }); }
  $$("nav button").forEach(b => { b.onclick = () => open(b.dataset.page); });
  $$("[data-mode]").forEach(b => { b.onclick = () => { if (state.mode === b.dataset.mode) return; state.mode = b.dataset.mode; $$("[data-mode]").forEach(x => x.setAttribute("aria-checked", x === b)); buildForm(); update(); }; });
  $$("[data-look]").forEach(b => { b.onclick = () => { scene.look(b.dataset.look); press(b.dataset.look); }; });
  $("#heat").onchange = e => { scene.temperature = e.target.checked; scene.build(); };
  $("#labels").onchange = e => { scene.labels = e.target.checked; scene.dirty = true; };
  $("#hour").oninput = () => { play(false); moveSun(); };
  $("#sunday").onchange = e => { e.target.dataset.touched = 1; moveSun(); };
  $("#play").onclick = () => play(!playing);
  $("#showing button").onclick = () => show();
  $("#notes").onclick = () => { open("field"); $("#results .notes")?.scrollIntoView({ block: "end" }); };
  $("#print").onclick = () => print(); addEventListener("beforeprint", () => { if (!state.problem) summary(); });
  $("#reset").onclick = () => { state.now = { ...state.first }; delete $("#sunday").dataset.touched; document.activeElement?.blur(); syncForm(); update(); };
  $("#run").onclick = run; $("#find").oninput = () => all();
  $("#save").onclick = async () => { say("Saving the results"); try { say(`Results saved in ${(await ask("/api/save", asked())).folder}`); } catch (e) { say(plain(e.message), true); } };
  buildForm(); await update();
}
start().catch(e => { say("The program does not answer", true); console.error(e); });
window.tool = { state, get scene() { return scene; } };
