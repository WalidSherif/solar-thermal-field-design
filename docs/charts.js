// Small charts in SVG: lines over the day and stacked bars. Pointing at a chart shows its values.

const NS = "http://www.w3.org/2000/svg";
export const number = (v, digits = 0) => v == null ? "–" : v.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits }).replace("-", "−");

function node(parent, name, set = {}, text) {
  const e = document.createElementNS(NS, name);
  for (const [k, v] of Object.entries(set)) e.setAttribute(k, v);
  if (text != null) e.textContent = text;
  parent.appendChild(e); return e;
}
function ticks(low, high, count = 4) {
  const raw = (high - low) / count || 1, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].find(s => s * p >= raw) * p, out = [];
  for (let v = Math.ceil(low / step) * step; v <= high + step * 1e-6; v += step) out.push(+v.toFixed(6));
  if (out[out.length - 1] < high - step * 1e-6) out.push(+(out[out.length - 1] + step).toFixed(6));
  return out;
}
const tip = document.createElement("div"); tip.className = "tip"; tip.hidden = true; document.body.appendChild(tip);
function showTip(e, title, rows) {
  tip.replaceChildren(Object.assign(document.createElement("strong"), { textContent: title }));
  for (const [colour, name, value] of rows) {
    const r = document.createElement("div"), i = document.createElement("i"), n = document.createElement("span"), b = document.createElement("b");
    i.style.background = colour; n.textContent = name; b.textContent = value; r.append(i, n, b); tip.append(r);
  }
  tip.hidden = false;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = `${Math.min(innerWidth - w - 8, e.clientX + 16)}px`; tip.style.top = `${Math.max(8, Math.min(innerHeight - h - 8, e.clientY - h - 12))}px`;
}

// options: title, unit, digits, labels (x axis), every (which labels are shown), series [{name, colour, values}], target, from (lowest y), bars
export function chart(box, o) {
  const draw = () => {
    const W = box.clientWidth, H = box.clientHeight; if (W < 60 || H < 60) return;
    box.replaceChildren();
    const svg = node(box, "svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${o.title}, ${o.unit}` });
    const n = o.labels.length, L = 44, R = 10, T = 28, B = 22, w = W - L - R, h = H - T - B;
    const sums = o.bars ? o.labels.map((_, i) => o.series.reduce((s, q) => s + (q.values[i] || 0), 0)) : o.series.flatMap(s => s.values.filter(v => v != null));
    const top = Math.max(o.target || 0, o.to || 0, ...sums, 1e-9), low = o.from ?? 0, marks = ticks(low, top), high = marks[marks.length - 1];
    const x = i => L + (i + 0.5) * w / n, y = v => T + h - (v - low) / (high - low) * h;
    node(node(svg, "text", { x: 0, y: 14, class: "chart-title" }, o.title), "tspan", { class: "chart-unit", dx: 7 }, o.note ? `${o.unit}, ${o.note}` : o.unit);
    for (const v of marks) {
      node(svg, "line", { x1: L, x2: W - R, y1: y(v), y2: y(v), class: v === low ? "axis" : "grid" });
      node(svg, "text", { x: L - 7, y: y(v) + 4, class: "tick", "text-anchor": "end" }, number(v, v % 1 ? 1 : 0));
    }
    o.labels.forEach((t, i) => { if (i % (o.every || 1) === (o.shift || 0)) node(svg, "text", { x: x(i), y: H - 6, class: "tick", "text-anchor": "middle" }, t); });
    if (o.target) {
      node(svg, "line", { x1: L, x2: W - R, y1: y(o.target), y2: y(o.target), class: "target" });
      node(svg, "text", { x: L + 4, y: y(o.target) - 5, class: "tick" }, "required");
    }
    if (o.bars) {
      const bw = Math.min(30, w / n * 0.68);
      o.labels.forEach((_, i) => {
        let base = 0;
        for (const s of o.series) {
          const v = s.values[i] || 0; if (v <= 0) continue;
          const a = y(base + v), b = y(base), gap = base ? 1.5 : 0;
          if (b - a - gap > 0.3) node(svg, "rect", { x: x(i) - bw / 2, y: a, width: bw, height: b - a - gap, fill: s.hollow ? "#fff" : s.colour, stroke: s.colour, "stroke-width": s.hollow ? 1.2 : 0 });
          base += v;
        }
      });
    } else for (const s of o.series) {
      let d = "", on = false;
      s.values.forEach((v, i) => { if (v == null) { on = false; return; } d += `${on ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`; on = true; });
      node(svg, "path", { d, fill: "none", stroke: s.colour, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" });
    }
    const guide = node(svg, "line", { y1: T, y2: T + h, class: "guide", visibility: "hidden" }), dots = o.bars ? [] : o.series.map(s => node(svg, "circle", { r: 4, fill: s.colour, stroke: "#fff", "stroke-width": 2, visibility: "hidden" }));
    const zone = node(svg, "rect", { x: L, y: T, width: Math.max(1, w), height: Math.max(1, h), fill: "transparent" });
    zone.addEventListener("pointermove", e => {
      const i = Math.max(0, Math.min(n - 1, Math.floor((e.clientX - svg.getBoundingClientRect().left - L) / w * n)));
      guide.setAttribute("x1", x(i)); guide.setAttribute("x2", x(i)); guide.setAttribute("visibility", "visible");
      dots.forEach((c, k) => { const v = o.series[k].values[i]; c.setAttribute("visibility", v == null ? "hidden" : "visible"); if (v != null) { c.setAttribute("cx", x(i)); c.setAttribute("cy", y(v)); } });
      showTip(e, o.heading ? o.heading(i) : o.labels[i], o.series.map(s => [s.colour, s.name, `${number(s.values[i], o.digits || 0)} ${o.unit}`]));
    });
    zone.addEventListener("pointerleave", () => { tip.hidden = true; for (const e of [guide, ...dots]) e.setAttribute("visibility", "hidden"); });
  };
  box._draw = draw; draw();
  if (!box._watch) { box._watch = new ResizeObserver(() => box._draw()); box._watch.observe(box); }
}
