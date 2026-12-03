// Hand-built SVG/HTML charts: thin marks, recessive grid, one axis, hover on everything.
import { esc } from "./md.js";
import { icon } from "./icons.js";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
function compact(n) {
  const a = Math.abs(n), s = n < 0 ? "−" : "";
  if (a >= 1e9) return s + (a / 1e9).toFixed(2).replace(/\.?0+$/, "") + "B";
  if (a >= 1e6) return s + (a / 1e6).toFixed(a >= 1e8 ? 0 : 1).replace(/\.0$/, "") + "M";
  if (a >= 1e4) return s + (a / 1e3).toFixed(0) + "K";
  return s + Math.round(a).toLocaleString("en-US");
}
export const fmt = {
  int: (n) => Math.round(n).toLocaleString("en-US"),
  compact,
  money: (n) => (n < 0 ? "−$" : "$") + compact(Math.abs(n)),
  rate: (n) => (n == null || !isFinite(n) ? "n/a" : `$${n.toFixed(2)}`),
  share: (x, d = 1) => `${(x * 100).toFixed(d)}%`,
  pct(x, d = 1) {
    if (x == null || !isFinite(x)) return "n/a";
    const v = Math.abs(x * 100).toFixed(d);
    return Number(v) === 0 ? `${v}%` : `${x > 0 ? "+" : "−"}${v}%`;
  },
  month: (l) => `${MONTHS[Number(l.slice(5, 7)) - 1]} ${l.slice(0, 4)}`,
  monthShort: (l) => (/^\d{4}-\d{2}$/.test(l) ? `${MONTHS[Number(l.slice(5, 7)) - 1]} '${l.slice(2, 4)}` : l),
};
export function value(v, f) {
  if (typeof v === "string") return v;
  switch (f) {
    case "money": return fmt.money(v);
    case "rate": return fmt.rate(v);
    case "share": return fmt.share(v);
    case "int": return fmt.int(v);
    case "text": return String(v);
    default: return fmt.compact(v);
  }
}
const signed = (v, f) => (v > 0 ? "+" : "") + value(v, f);
function axis(v, f) {
  if (v === 0) return f === "money" || f === "rate" ? "$0" : "0";
  if (f === "money") return "$" + compact(v);
  if (f === "rate") return "$" + (v >= 10 ? Math.round(v) : v.toFixed(v % 1 ? 1 : 0));
  if (f === "share") return fmt.share(v, 0);
  return compact(v);
}

// ---------- shared tooltip ----------
const tip = () => document.getElementById("tip");
function showTip(html, x, y) {
  const t = tip();
  t.innerHTML = html;
  t.classList.add("show");
  const r = t.getBoundingClientRect();
  let left = x + 14, top = y - r.height - 12;
  if (left + r.width > window.innerWidth - 8) left = x - r.width - 14;
  if (top < 8) top = y + 16;
  t.style.left = `${Math.max(8, left)}px`;
  t.style.top = `${top}px`;
}
function hideTip() { tip().classList.remove("show"); }
const row = (k, v) => `<div class="t-row"><span>${k}</span><b>${v}</b></div>`;

function niceScale(min, max, count = 4) {
  if (max <= min) max = min + 1;
  const raw = (max - Math.min(0, min)) / count;
  const e = Math.pow(10, Math.floor(Math.log10(raw)));
  const f = raw / e;
  const step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * e;
  const top = Math.ceil(max / step) * step;
  const bottom = min < 0 ? Math.floor(min / step) * step : 0;
  const ticks = [];
  for (let v = bottom; v <= top + step / 2; v += step) ticks.push(Math.round(v / step) * step);
  return { top, bottom, ticks };
}

let gradId = 0;
const COLORS = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)"];

// ---------- line (with optional forecast band) ----------
function linePlot(spec, plot) {
  const n = spec.x.length;
  const fc = spec.forecast;
  const series = spec.series;
  const f = spec.format;
  let geo = null;
  const id = `g${++gradId}`;

  function draw() {
    const W = Math.max(280, plot.clientWidth || 640);
    const H = spec.height ?? (W < 520 ? 200 : 240);
    const m = { l: 50, r: 12, t: 14, b: 26 };
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const vals = series.flatMap((s) => s.values);
    if (fc) vals.push(...fc.hi, ...fc.lo);
    const { top, bottom, ticks } = niceScale(Math.min(0, ...vals), Math.max(1e-9, ...vals));
    const X = (i) => m.l + (n === 1 ? iw / 2 : (i * iw) / (n - 1));
    const Y = (v) => m.t + ih - ((v - bottom) / (top - bottom)) * ih;
    geo = { m, iw, ih, X, Y, W, H };
    const parts = [];
    parts.push(`<defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="var(--s1)" stop-opacity="0.13"/><stop offset="100%" stop-color="var(--s1)" stop-opacity="0"/></linearGradient></defs>`);
    ticks.forEach((t) => {
      parts.push(`<line x1="${m.l}" x2="${W - m.r}" y1="${Y(t)}" y2="${Y(t)}" stroke="${t === 0 ? "var(--axis)" : "var(--grid)"}" stroke-width="1"/>`);
      parts.push(`<text x="${m.l - 8}" y="${Y(t) + 3.5}" text-anchor="end">${axis(t, f)}</text>`);
    });
    const every = Math.max(1, Math.ceil(n / Math.max(2, Math.floor(iw / 58))));
    for (let i = 0; i < n; i += every) parts.push(`<text x="${X(i)}" y="${H - 7}" text-anchor="middle">${esc(fmt.monthShort(spec.x[i]))}</text>`);

    if (fc) {
      const fs = fc.start;
      const last = series[0].values[fs - 1];
      const up = [[X(fs - 1), Y(last)], ...fc.hi.map((v, k) => [X(fs + k), Y(v)])];
      const dn = [...fc.lo.map((v, k) => [X(fs + k), Y(v)])].reverse();
      parts.push(`<path d="M${[...up, ...dn].map((p) => p.join(",")).join("L")}Z" fill="var(--band)"/>`);
      parts.push(`<line x1="${X(fs - 1)}" x2="${X(fs - 1)}" y1="${m.t}" y2="${m.t + ih}" stroke="var(--axis)" stroke-dasharray="3 3"/>`);
      parts.push(`<path d="M${X(fs - 1)},${Y(last)}${fc.values.map((v, k) => `L${X(fs + k)},${Y(v)}`).join("")}" fill="none" stroke="var(--s1)" stroke-width="2" stroke-dasharray="5 4" stroke-linecap="round" stroke-linejoin="round"/>`);
    }
    series.forEach((s, si) => {
      const d = s.values.map((v, i) => `${i ? "L" : "M"}${X(i)},${Y(v)}`).join("");
      if (series.length === 1) parts.push(`<path d="${d}L${X(s.values.length - 1)},${Y(Math.max(0, bottom))}L${X(0)},${Y(Math.max(0, bottom))}Z" fill="url(#${id})"/>`);
      parts.push(`<path d="${d}" fill="none" stroke="${COLORS[si]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`);
      const li = s.values.length - 1;
      parts.push(`<circle cx="${X(li)}" cy="${Y(s.values[li])}" r="3.4" fill="${COLORS[si]}" stroke="var(--chart-surface)" stroke-width="2"/>`);
    });
    parts.push(`<g class="hover" visibility="hidden"><line class="crosshair" y1="${m.t}" y2="${m.t + ih}"/></g>`);
    parts.push(`<rect class="hit" x="${m.l}" y="0" width="${iw}" height="${H}" fill="transparent"/>`);
    plot.innerHTML = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(spec.title ?? "Line chart")}">${parts.join("")}</svg>`;
  }

  function onMove(e) {
    if (!geo) return;
    const svg = plot.querySelector("svg");
    if (!svg) return;
    const r = svg.getBoundingClientRect();
    const i = Math.max(0, Math.min(n - 1, Math.round(((e.clientX - r.left - geo.m.l) / geo.iw) * (n - 1))));
    const g = svg.querySelector(".hover");
    g.setAttribute("visibility", "visible");
    g.querySelectorAll("circle").forEach((c) => c.remove());
    const cl = g.querySelector("line");
    cl.setAttribute("x1", geo.X(i));
    cl.setAttribute("x2", geo.X(i));
    const rows = [];
    series.forEach((s, si) => {
      if (i < s.values.length) {
        g.insertAdjacentHTML("beforeend", `<circle cx="${geo.X(i)}" cy="${geo.Y(s.values[i])}" r="4.5" fill="${COLORS[si]}" stroke="var(--chart-surface)" stroke-width="2"/>`);
        rows.push(row(`<i class="sw" style="background:${COLORS[si]}"></i>${esc(s.name)}`, value(s.values[i], f)));
        if (series.length === 1 && i >= 12) {
          const prev = s.values[i - 12];
          if (prev > 0 && spec.weeks) rows.push(row("YoY (per week)", fmt.pct((s.values[i] / spec.weeks[i]) / (prev / spec.weeks[i - 12]) - 1)));
          else if (prev > 0) rows.push(row("YoY", fmt.pct(s.values[i] / prev - 1)));
        }
      }
    });
    if (fc && i >= fc.start) {
      const k = i - fc.start;
      g.insertAdjacentHTML("beforeend", `<circle cx="${geo.X(i)}" cy="${geo.Y(fc.values[k])}" r="4.5" fill="var(--chart-surface)" stroke="var(--s1)" stroke-width="2"/>`);
      rows.push(row(`<i class="sw" style="background:var(--s1);opacity:.55"></i>Forecast`, value(fc.values[k], f)));
      rows.push(row("80% range", `${value(fc.lo[k], f)} – ${value(fc.hi[k], f)}`));
    }
    const wk = spec.weeks?.[i];
    showTip(`<div class="t-title">${esc(fmt.month(spec.x[i]))}</div>${rows.join("")}${wk ? `<div class="t-note">${wk} invoice weeks</div>` : ""}`, e.clientX, e.clientY);
  }
  function onLeave() {
    hideTip();
    plot.querySelector(".hover")?.setAttribute("visibility", "hidden");
  }
  plot.addEventListener("mousemove", onMove);
  plot.addEventListener("mouseleave", onLeave);
  return draw;
}

// ---------- vertical columns ----------
function columnPlot(spec, plot) {
  const n = spec.x.length;
  function draw() {
    const W = Math.max(260, plot.clientWidth || 600);
    const H = 180;
    const m = { l: 40, r: 8, t: 18, b: 24 };
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const { top, ticks } = niceScale(0, Math.max(...spec.values) * 1.04, 3);
    const Y = (v) => m.t + ih - (v / top) * ih;
    const slot = iw / n;
    const bw = Math.min(40, slot - 2, Math.max(6, slot * 0.7));
    const parts = [];
    ticks.forEach((t) => {
      parts.push(`<line x1="${m.l}" x2="${W - m.r}" y1="${Y(t)}" y2="${Y(t)}" stroke="${t === 0 ? "var(--axis)" : "var(--grid)"}"/>`);
      parts.push(`<text x="${m.l - 8}" y="${Y(t) + 3.5}" text-anchor="end">${axis(t, spec.format)}</text>`);
    });
    spec.values.forEach((v, i) => {
      const x = m.l + i * slot + (slot - bw) / 2, y = Y(v), h = Y(0) - y, r = Math.min(3, bw / 2, h);
      const muted = spec.highlightMin != null && v < spec.highlightMin;
      parts.push(`<path data-i="${i}" class="col" d="M${x},${Y(0)}V${y + r}Q${x},${y} ${x + r},${y}H${x + bw - r}Q${x + bw},${y} ${x + bw},${y + r}V${Y(0)}Z" fill="${muted ? "var(--surface-3)" : "var(--s1)"}"/>`);
      parts.push(`<text x="${x + bw / 2}" y="${H - 7}" text-anchor="middle">${esc(spec.x[i])}</text>`);
    });
    if (spec.baseline) parts.push(`<line x1="${m.l}" x2="${W - m.r}" y1="${Y(spec.baseline)}" y2="${Y(spec.baseline)}" stroke="var(--ink-3)" stroke-dasharray="3 3"/><text x="${W - m.r}" y="${Y(spec.baseline) - 5}" text-anchor="end">avg</text>`);
    plot.innerHTML = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(spec.title ?? "Column chart")}">${parts.join("")}</svg>`;
    plot.querySelectorAll(".col").forEach((c) => {
      c.addEventListener("mousemove", (e) => {
        const i = Number(c.dataset.i);
        plot.querySelectorAll(".col").forEach((o) => o.setAttribute("opacity", o === c ? "1" : "0.5"));
        showTip(`<div class="t-title">${esc(spec.x[i])}</div>${row(esc(spec.valueLabel ?? (spec.baseline ? "Index (100 = avg)" : "Value")), value(spec.values[i], spec.format))}`, e.clientX, e.clientY);
      });
      c.addEventListener("mouseleave", () => { hideTip(); plot.querySelectorAll(".col").forEach((o) => o.removeAttribute("opacity")); });
    });
  }
  return draw;
}

// ---------- horizontal bars (HTML) ----------
function barList(spec) {
  const wrap = document.createElement("div");
  wrap.className = "bars";
  const change = spec.metric === "change";
  const f = spec.format;
  const items = spec.items;
  const vals = items.filter((d) => !d.total).map((d) => d.value ?? 0);
  const min = Math.min(0, ...vals), max = Math.max(0, ...vals);
  const range = max - min || 1;
  const zero = (-min / range) * 100;
  items.forEach((d) => {
    const v = d.value ?? 0;
    const el = document.createElement("div");
    el.className = `bar-row${d.total ? " total" : ""}`;
    const width = d.total ? 0 : (Math.abs(v) / range) * 100;
    const left = v < 0 ? zero - width : zero;
    const delta = d.delta != null && isFinite(d.delta) ? `<span class="pill-delta ${d.delta >= 0 ? "up" : "down"}">${fmt.pct(d.delta)}</span>` : "";
    el.innerHTML = `<div class="lbl">${esc(d.label)}${d.sub && change ? `<small>${esc(d.sub)}</small>` : ""}</div>
      <div class="track">${min < 0 ? `<span class="zero" style="left:${zero}%"></span>` : ""}${d.total ? "" : `<span class="bar ${change ? (v < 0 ? "neg" : "pos") : ""}" style="left:${left}%;width:0%"></span>`}</div>
      <div class="val">${change ? signed(v, f) : value(v, f)}${change ? "" : delta}</div>`;
    if (!d.total) requestAnimationFrame(() => requestAnimationFrame(() => { const b = el.querySelector(".bar"); if (b) b.style.width = `${Math.max(width, v === 0 ? 0 : 0.6)}%`; }));
    el.addEventListener("mousemove", (e) => showTip(
      `<div class="t-title">${esc(d.label)}</div>${row(change ? "Change" : "Value", change ? signed(v, f) : value(v, f))}${d.delta != null ? row("YoY", fmt.pct(d.delta)) : ""}${d.sub ? `<div class="t-note">${esc(d.sub)}</div>` : ""}`,
      e.clientX, e.clientY));
    el.addEventListener("mouseleave", hideTip);
    wrap.appendChild(el);
  });
  return wrap;
}

// ---------- clickable list ----------
function rowList(spec) {
  const wrap = document.createElement("div");
  wrap.className = "rows";
  if (!spec.rows.length) { wrap.innerHTML = `<div class="rows-empty">Nothing to flag.</div>`; return wrap; }
  spec.rows.forEach((r) => {
    const el = document.createElement(r.ask ? "button" : "div");
    el.className = "row-item";
    el.innerHTML = `<div class="r-main"><div class="r-label">${esc(r.label)}</div>${r.sub ? `<div class="r-sub">${esc(r.sub)}</div>` : ""}</div><div class="r-val">${esc(value(r.value, spec.format))}</div>`;
    if (r.ask) el.addEventListener("click", () => document.dispatchEvent(new CustomEvent("ask", { detail: { text: r.ask, fresh: true } })));
    wrap.appendChild(el);
  });
  return wrap;
}

function statTiles(spec) {
  const wrap = document.createElement("div");
  wrap.className = "stats";
  spec.items.forEach((s) => {
    const el = document.createElement("div");
    el.className = "stat";
    const delta = s.delta != null && isFinite(s.delta)
      ? `<div class="delta"><span class="${Math.abs(s.delta) < 0.0005 ? "" : s.delta > 0 ? "up" : "down"}">${fmt.pct(s.delta)}</span>${esc(s.deltaLabel ?? "")}</div>`
      : s.hint ? `<div class="delta">${esc(s.hint)}</div>` : "";
    const text = value(s.value, s.format);
    el.innerHTML = `<div class="label" title="${esc(s.label)}">${esc(s.label)}</div><div class="value${text.length > 9 ? " sm" : ""}">${esc(text)}</div>${delta}`;
    wrap.appendChild(el);
  });
  return wrap;
}

function tableFor(spec) {
  let head = [], rows = [];
  const f = spec.format;
  if (spec.type === "line") {
    head = ["Month", ...(spec.weeks ? ["Invoice weeks"] : []), ...spec.series.map((s) => s.name), ...(spec.forecast ? ["Forecast", "Low (80%)", "High (80%)"] : [])];
    rows = spec.x.map((l, i) => {
      const r = [fmt.month(l), ...(spec.weeks ? [spec.weeks[i]] : []), ...spec.series.map((s) => (i < s.values.length ? value(s.values[i], f === "rate" ? "rate" : "int") : ""))];
      if (spec.forecast) {
        const k = i - spec.forecast.start;
        r.push(...(k >= 0 ? [fmt.int(spec.forecast.values[k]), fmt.int(spec.forecast.lo[k]), fmt.int(spec.forecast.hi[k])] : ["", "", ""]));
      }
      return r;
    });
  } else if (spec.type === "bars") {
    head = ["", spec.metric === "change" ? "Change" : "Value", "Detail"];
    rows = spec.items.map((d) => [d.label, spec.metric === "change" ? signed(d.value, f) : value(d.value, f), [d.sub, d.delta != null ? `${fmt.pct(d.delta)} YoY` : null].filter(Boolean).join(" · ")]);
  } else if (spec.type === "columns") {
    head = ["", spec.valueLabel ?? "Value"];
    rows = spec.x.map((l, i) => [l, value(spec.values[i], spec.format)]);
  } else if (spec.type === "list") {
    head = ["Account", "Detail", "Value"];
    rows = spec.rows.map((r) => [r.label, r.sub ?? "", value(r.value, spec.format)]);
  } else if (spec.type === "table") {
    head = spec.columns;
    rows = spec.rows;
  }
  return `<div class="table-scroll"><table class="data-table"><thead><tr>${head.map((h, i) => `<th class="${i ? "num" : ""}">${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c, i) => `<td class="${i ? "num" : ""}">${esc(String(c))}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

export function renderChart(spec) {
  if (spec.type === "stats") return statTiles(spec);
  const card = document.createElement("div");
  card.className = "card";
  const tools = spec.type === "table" ? "" : `<button class="ghost" data-view="table" aria-pressed="false">Table</button>`;
  card.innerHTML = `<div class="card-head"><div><div class="card-title">${esc(spec.title ?? "")}</div>${spec.subtitle ? `<div class="card-sub">${esc(spec.subtitle)}</div>` : ""}</div>
    <div class="card-tools">${tools}<button class="ghost" data-view="csv" title="Copy as CSV" aria-label="Copy as CSV">${icon("copy", "icon-sm")}</button></div></div>`;
  if (spec.type === "line") {
    const items = spec.series.length > 1 || spec.forecast ? spec.series.map((s, i) => `<span><i class="line" style="background:${COLORS[i]}"></i>${esc(s.name)}</span>`) : [];
    if (spec.forecast) items.push(`<span><i class="dash" style="border-color:var(--s1)"></i>Forecast</span><span><i style="background:var(--band)"></i>80% range</span>`);
    if (items.length) card.insertAdjacentHTML("beforeend", `<div class="legend">${items.join("")}</div>`);
  }
  const body = document.createElement("div");
  body.className = "plot";
  card.appendChild(body);
  let draw = null;
  const paint = () => {
    if (spec.type === "bars") body.appendChild(barList(spec));
    else if (spec.type === "list") body.appendChild(rowList(spec));
    else if (spec.type === "table") body.innerHTML = tableFor(spec);
  };
  if (spec.type === "line") draw = linePlot(spec, body);
  else if (spec.type === "columns") draw = columnPlot(spec, body);
  else paint();
  if (draw) {
    let w = 0;
    new ResizeObserver(() => { if (body.clientWidth && body.clientWidth !== w && !body.dataset.table) { w = body.clientWidth; draw(); } }).observe(body);
  }
  const tBtn = card.querySelector('[data-view="table"]');
  tBtn?.addEventListener("click", () => {
    const on = !body.dataset.table;
    tBtn.classList.toggle("on", on);
    tBtn.setAttribute("aria-pressed", String(on));
    if (on) { body.dataset.table = "1"; body.innerHTML = tableFor(spec); }
    else { delete body.dataset.table; body.innerHTML = ""; if (draw) draw(); else paint(); }
  });
  const csvBtn = card.querySelector('[data-view="csv"]');
  csvBtn.addEventListener("click", async () => {
    const tmp = document.createElement("div");
    tmp.innerHTML = tableFor(spec);
    const csv = [...tmp.querySelectorAll("tr")].map((tr) => [...tr.children].map((c) => `"${c.textContent.replace(/"/g, '""')}"`).join(",")).join("\n");
    try {
      await navigator.clipboard.writeText(csv);
      csvBtn.innerHTML = icon("check", "icon-sm");
      setTimeout(() => (csvBtn.innerHTML = icon("copy", "icon-sm")), 1400);
    } catch { /* clipboard blocked */ }
  });
  return card;
}

export function sparkline(values, w = 84, h = 24) {
  const max = Math.max(...values, 1), min = Math.min(...values, 0);
  const X = (i) => (i * (w - 4)) / (values.length - 1) + 2;
  const Y = (v) => h - 3 - ((v - min) / (max - min || 1)) * (h - 6);
  const d = values.map((v, i) => `${i ? "L" : "M"}${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join("");
  return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><path d="${d}" fill="none" stroke="var(--s1)" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/></svg>`;
}
