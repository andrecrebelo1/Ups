// The analyst. Every number the app shows comes from here.
// Data: monthly pieces + revenue by customer × service level.
//
// Key modelling choice: UPS invoices weekly, so a month's total depends on how many invoice
// weeks fall in it (5-Wednesday months carry ~20% more volume). We detect the invoice weekday
// from the data, convert months to a per-invoice-week run-rate, compare and forecast on that
// basis ("like-for-like"), and convert back with the calendar.
//
// Each tool returns { title, data (facts for the AI model), charts (UI specs), narrative (offline answer) }.
import { calendarSeasonality, forecastSeries, monthOf, nextLabels } from "./forecast.js";
import * as f from "./format.js";

const OTHER_RE = /^(other|others|all other|rest|long tail)$/i;
const sumRange = (arr, a, b) => { let s = 0; for (let i = Math.max(0, a); i < b; i++) s += arr[i]; return s; };
const mean = (a) => a.reduce((s, v) => s + v, 0) / (a.length || 1);
const Z80 = 1.2816;
const SL_BACKTEST = { 1: 6.3, 2: 4.0, 3: 5.2 }; // Radar v3 rolling backtest, % WAPE per service-level total
const WD = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

function weekdayCount(label, wd) {
  const y = Number(label.slice(0, 4)), m = Number(label.slice(5, 7));
  const days = new Date(Date.UTC(y, m, 0)).getUTCDate();
  let n = 0;
  for (let d = 1; d <= days; d++) if ((new Date(Date.UTC(y, m - 1, d)).getUTCDay() + 6) % 7 === wd) n++;
  return n;
}
const daysIn = (label) => new Date(Date.UTC(Number(label.slice(0, 4)), Number(label.slice(5, 7)), 0)).getUTCDate();

function noise(series) {
  const r = series.map((v, i) => v / (mean(series.slice(Math.max(0, i - 6), i + 7)) || 1));
  const m = mean(r);
  return Math.sqrt(mean(r.map((x) => (x - m) ** 2)));
}

/** Find the weekday whose count per month best explains month-to-month swings. */
export function detectInvoiceWeekday(series, labels) {
  if (series.length < 12) return { weekday: -1, gain: 0 };
  const base = noise(series.map((v, i) => v / daysIn(labels[i])));
  let best = { weekday: -1, cv: base };
  for (let wd = 0; wd < 7; wd++) {
    const cv = noise(series.map((v, i) => v / weekdayCount(labels[i], wd)));
    if (cv < best.cv) best = { weekday: wd, cv };
  }
  return best.cv < base * 0.85 ? { weekday: best.weekday, gain: 1 - best.cv / base } : { weekday: -1, gain: 0 };
}

function serviceNames(codes) {
  const map = {};
  for (const part of (process.env.SERVICE_NAMES ?? "").split(/[;,]/)) {
    const [k, ...v] = part.split("=");
    if (k?.trim() && v.length) map[k.trim()] = v.join("=").trim();
  }
  return codes.map((c) => map[c] ?? (/^\d+$/.test(c) ? `Level ${c}` : c));
}

export class Analyst {
  constructor(ds, info = {}) {
    if (ds.schema !== 2) throw new Error("This vault uses an old format. Re-import your CSV (npm run import -- file.csv).");
    this.info = info;
    this.source = ds.source;
    this.labels = ds.months;
    this.nM = this.labels.length;
    this.serviceCodes = ds.services;
    this.services = serviceNames(ds.services);
    this.customers = ds.customers.map((c, i) => ({ name: c.name, idx: i, isOther: OTHER_RE.test(c.name) }));
    this.accounts = this.customers.filter((c) => !c.isOther);
    this.byName = new Map(this.customers.map((c) => [c.name, c]));
    this.radar = null;
    this.other = this.customers.find((c) => c.isOther) ?? null;
    const sortedNames = this.accounts.map((c) => c.name).sort((x, y) => x.localeCompare(y, "en", { numeric: true }));
    this.firstCode = sortedNames[0];
    this.lastCode = sortedNames[sortedNames.length - 1];
    this.pseudonymised = this.accounts.length > 0 && this.accounts.every((c) => /^[A-Z]{1,3}-?\d{2,6}$/i.test(c.name));
    this.P = ds.pieces;
    this.R = ds.revenue;

    // Per-customer monthly totals (all services) for speed.
    const tot = (cube) => cube.map((ps) => { const out = new Array(this.nM).fill(0); for (const arr of ps) for (let m = 0; m < this.nM; m++) out[m] += arr[m]; return out; });
    this.CP = tot(this.P);
    this.CR = tot(this.R);
    const all = this.customers.map((c) => c.idx);
    this.totalP = this.series("pieces", { customers: all });
    this.totalR = this.series("revenue", { customers: all });
    this.records = ds.rows ?? this.customers.length * this.services.length * this.nM;

    const inv = detectInvoiceWeekday(this.totalP, this.labels);
    this.invoiceWeekday = inv.weekday;
    this.calendarGain = inv.gain;
    this.weeksOf = (label) => (inv.weekday >= 0 ? weekdayCount(label, inv.weekday) : daysIn(label) / 7);
    this.weeks = this.labels.map(this.weeksOf);
    this.seasonP = calendarSeasonality(this.rate(this.totalP), this.labels);
    this.seasonR = calendarSeasonality(this.rate(this.totalR), this.labels);

    // Size bands by last-12-month revenue.
    const p = this.period("last12");
    const ranked = this.accounts.map((c) => ({ c, v: sumRange(this.CR[c.idx], p.a, p.b) })).sort((a, b) => b.v - a.v);
    ranked.forEach((r, i) => { r.c.rank = i + 1; r.c.band = i < 10 ? "Top 10" : i < 50 ? "11–50" : i < 200 ? "51–200" : "201+"; });
    if (this.other) this.other.band = "Other (long tail)";
  }

  // ---------- basics ----------
  rate(series) { return series.map((v, i) => v / this.weeks[i]); }

  series(metric, { customers, services } = {}) {
    if (!customers && !services && this.totalP) return metric === "revenue" ? this.totalR : this.totalP;
    const cube = metric === "revenue" ? this.R : this.P;
    const cs = customers ?? this.customers.map((c) => c.idx);
    const out = new Array(this.nM).fill(0);
    if (!services) {
      const tot = metric === "revenue" ? this.CR : this.CP;
      for (const c of cs) for (let m = 0; m < this.nM; m++) out[m] += tot[c][m];
      return out;
    }
    for (const c of cs) for (const s of services) for (let m = 0; m < this.nM; m++) out[m] += cube[c][s][m];
    return out;
  }

  period(key = "last12") {
    const n = this.nM;
    const lastYear = this.labels[n - 1].slice(0, 4);
    const k = String(key ?? "last12").toLowerCase().replace(/\s+/g, "");
    let a, b, label;
    const m = k.match(/^last(\d+)$/);
    if (m) { const len = Math.max(1, Math.min(n, Number(m[1]))); a = n - len; b = n; label = `Last ${len} months`; }
    else if (k === "ytd") { a = this.labels.findIndex((l) => l.startsWith(lastYear)); b = n; label = `${lastYear} YTD`; }
    else if (/^\d{4}$/.test(k)) {
      a = this.labels.findIndex((l) => l.startsWith(k));
      if (a < 0) throw new Error(`No data for ${k}. The data covers ${f.range(this.labels[0], this.labels[n - 1])}.`);
      b = a; while (b < n && this.labels[b].startsWith(k)) b++;
      label = b - a < 12 ? `${k} (${b - a} mo)` : k;
    } else if (k === "all") { a = 0; b = n; label = "All history"; }
    else return this.period("last12");
    const prev = a - 12 >= 0 ? { a: a - 12, b: b - 12 } : null;
    return { a, b, label, range: f.range(this.labels[a], this.labels[b - 1]), prev, weeks: sumRange(this.weeks, a, b), prevWeeks: prev ? sumRange(this.weeks, prev.a, prev.b) : null };
  }

  /** Like-for-like growth: per invoice week, so a 53- vs 52-week year doesn't distort it. */
  growth(cur, prev, p) {
    if (!p.prev || !(prev > 0)) return null;
    return (cur / p.weeks) / (prev / p.prevWeeks) - 1;
  }

  findCustomer(q) {
    if (q == null || q === "") return null;
    if (typeof q === "object" && q.idx != null) return q;
    const s = String(q).trim();
    if (OTHER_RE.test(s) || /long tail/i.test(s)) return this.other;
    const exact = this.customers.find((c) => c.name.toLowerCase() === s.toLowerCase());
    if (exact) return exact;
    const num = s.match(/^(?:c(?:ustomer)?[\s#-]*)?0*(\d{1,6})$/i);
    if (num && this.pseudonymised) {
      const width = this.accounts[0].name.replace(/\D/g, "").length;
      const prefix = this.accounts[0].name.replace(/\d+$/, "");
      return this.customers.find((c) => c.name === `${prefix}${num[1].padStart(width, "0")}`) ?? null;
    }
    const n = s.toLowerCase();
    return this.customers.find((c) => c.name.toLowerCase().startsWith(n) && n.length >= 3) ?? null;
  }

  /** Customer references in free text: codes like C-0001, "c12", "customer 12". */
  mentionedCustomers(text) {
    const out = [];
    const seen = new Set();
    const re = this.pseudonymised ? /\b(?:c(?:ustomer)?[\s#-]*)(\d{1,6})\b/gi : null;
    if (re) for (const m of text.matchAll(re)) { const c = this.findCustomer(m[1]); if (c && !seen.has(c)) { seen.add(c); out.push(c); } }
    else for (const c of this.accounts) if (text.toLowerCase().includes(c.name.toLowerCase())) out.push(c);
    if (/\b(other|long tail)\b/i.test(text) && this.other && /\b(the )?(other|long tail) (bucket|accounts|customers)\b/i.test(text)) out.push(this.other);
    return out;
  }

  unknownCodes(text) {
    if (!this.pseudonymised) return [];
    return [...text.matchAll(/\b(?:c(?:ustomer)?[\s#-]*)(\d{1,6})\b/gi)].map((m) => m[0]).filter((code) => !this.findCustomer(code.replace(/^\D+/, "")));
  }

  findService(q) {
    if (q == null || q === "") return null;
    const s = String(q).toLowerCase().trim().replace(/^(service|level|svc|sl)\s*/, "");
    let i = this.serviceCodes.findIndex((c) => c.toLowerCase() === s);
    if (i < 0) i = this.services.findIndex((n) => n.toLowerCase() === String(q).toLowerCase().trim() || n.toLowerCase().includes(s));
    return i >= 0 ? i : null;
  }

  serviceList(service) {
    if (service == null || service === "") return null;
    const s = this.findService(service);
    if (s == null) throw new Error(`Unknown service level "${service}". Options: ${this.services.join(", ")}`);
    return [s];
  }

  coverage() {
    return { from: this.labels[0], to: this.labels[this.nM - 1], months: this.nM, accounts: this.accounts.length, hasOther: Boolean(this.other), services: this.services, records: this.records, invoiceWeekday: this.invoiceWeekday >= 0 ? WD[this.invoiceWeekday] : null };
  }

  yieldOf(rev, pcs) { return pcs > 0 ? rev / pcs : null; }

  /** Revenue per piece by service for a period (optionally for a set of customers). */
  serviceYields(p, customers) {
    return this.services.map((_, s) => {
      const r = sumRange(this.series("revenue", { customers, services: [s] }), p.a, p.b);
      const q = sumRange(this.series("pieces", { customers, services: [s] }), p.a, p.b);
      return this.yieldOf(r, q);
    });
  }

  /** Benchmark rates: what accounts of the same size band pay per piece, by service level. */
  peerYields(p, band) {
    this._peer ??= new Map();
    const key = `${p.a}:${p.b}:${band}`;
    if (!this._peer.has(key)) {
      const peers = this.accounts.filter((c) => !band || c.band === band).map((c) => c.idx);
      this._peer.set(key, this.serviceYields(p, peers.length ? peers : this.accounts.map((c) => c.idx)));
    }
    return this._peer.get(key);
  }

  /** Revenue vs. what the same pieces would bill at the peer-group rate for each service level. */
  rateIndex(ci, p, yields = this.peerYields(p, this.customers[ci].isOther ? null : this.customers[ci].band)) {
    let actual = 0, book = 0;
    this.services.forEach((_, s) => {
      const q = sumRange(this.P[ci][s], p.a, p.b);
      actual += sumRange(this.R[ci][s], p.a, p.b);
      if (yields[s] != null) book += q * yields[s];
    });
    return book > 0 ? { index: actual / book - 1, uplift: book - actual, book, actual } : null;
  }

  accountRows(p, services = null) {
    const ss = services ?? null;
    return this.accounts.map((c) => {
      const r = ss ? this.series("revenue", { customers: [c.idx], services: ss }) : this.CR[c.idx];
      const q = ss ? this.series("pieces", { customers: [c.idx], services: ss }) : this.CP[c.idx];
      const rev = sumRange(r, p.a, p.b), pcs = sumRange(q, p.a, p.b);
      const prevRev = p.prev ? sumRange(r, p.prev.a, p.prev.b) : 0;
      const prevPcs = p.prev ? sumRange(q, p.prev.a, p.prev.b) : 0;
      const prevScaled = p.prev ? prevRev * (p.weeks / p.prevWeeks) : 0;
      return { c, rev, pcs, prevRev, prevPcs, growth: this.growth(rev, prevRev, p), pcsGrowth: this.growth(pcs, prevPcs, p), change: rev - prevScaled, yield: this.yieldOf(rev, pcs) };
    });
  }

  forecastMetric(series, h) {
    const rateSeries = this.rate(series);
    const fc = forecastSeries(rateSeries, this.labels, h, series === this.totalR ? this.seasonR : this.seasonP);
    const w = fc.labels.map(this.weeksOf);
    return { ...fc, weeks: w, values: fc.values.map((v, k) => v * w[k]), lo: fc.lo.map((v, k) => v * w[k]), hi: fc.hi.map((v, k) => v * w[k]) };
  }

  // ---------- Radar v3 (Python LightGBM model, see radar/) ----------
  /** Attach sealed Radar v3 output. Returns { ok, why }. Without it every forecast uses Holt-Winters. */
  attachRadar(rd) {
    this.radar = null;
    if (!rd || rd.schema !== "radar-1") return { ok: false, why: "not a Radar file" };
    const expect = nextLabels(this.labels[this.nM - 1], 1)[0];
    if (rd.months[0] !== expect) return { ok: false, why: `Radar forecasts start ${rd.months[0]} but the data ends ${this.labels[this.nM - 1]}; re-run npm run radar:model` };
    const H = rd.months.length, S = this.services.length;
    const RP = new Map(), RR = new Map();
    for (const [name, bySl] of Object.entries(rd.forecast)) {
      const c = this.byName.get(name);
      if (!c || c.isOther) continue;
      const p = Array.from({ length: S }, () => new Array(H).fill(0)), r = Array.from({ length: S }, () => new Array(H).fill(0));
      for (const [code, v] of Object.entries(bySl)) {
        const s = this.serviceCodes.indexOf(String(code));
        if (s < 0) continue;
        for (let k = 0; k < H; k++) { p[s][k] += v.pieces[k]; r[s][k] += v.revenue[k]; }
      }
      RP.set(c.idx, p); RR.set(c.idx, r);
    }
    if (!RP.size) return { ok: false, why: "no Radar customers match the vault" };
    const rows = new Map(rd.radar.filter((r) => this.byName.has(r.customer)).map((r) => [r.customer, r]));
    // Working days in the next 3 months, implied by the model itself (forecast pieces ÷ pieces per day).
    let pcs3 = 0, ppd = 0;
    for (const r of rows.values()) { const a = RP.get(this.byName.get(r.customer).idx); if (a && r.ppd_next_3m > 0) { ppd += r.ppd_next_3m; for (const arr of a) pcs3 += arr[0] + arr[1] + arr[2]; } }
    this.radar = { model: rd.model, months: rd.months, H, RP, RR, rows, switchers: rd.switchers ?? [], acc: (rd.accuracy ?? []).find((a) => a.model === "radar_ml") ?? null, accuracy: rd.accuracy ?? [], days3: ppd > 0 ? pcs3 / ppd : 63 };
    return { ok: true };
  }

  /** Radar forecast for a scope; the OTHER long tail (not modelled by Radar) is added with Holt-Winters. Null → caller falls back. */
  radarForecast(metric, { customers, services } = {}, h = 6) {
    const R = this.radar;
    if (!R) return null;
    const cs = customers ?? this.customers.map((c) => c.idx);
    const ss = services ?? this.services.map((_, i) => i);
    const covered = cs.filter((i) => R.RP.has(i));
    if (!covered.length) return null;
    const hh = Math.max(1, Math.min(h, R.H));
    const cube = metric === "revenue" ? R.RR : R.RP;
    const values = new Array(hh).fill(0);
    for (const i of covered) { const arr = cube.get(i); for (const s of ss) for (let k = 0; k < hh; k++) values[k] += arr[s][k]; }
    let other = null;
    if (this.other && cs.includes(this.other.idx)) {
      const os = this.series(metric, { customers: [this.other.idx], services: services ?? undefined });
      if (os.some((v) => v)) { other = this.forecastMetric(os, hh); other.values.forEach((v, k) => { values[k] += v; }); }
    }
    const single = Boolean(customers) && covered.length === 1 && !other;
    // Service-level totals were backtested separately with the same rolling setup (radar/README.md).
    const slErr = !single && services?.length === 1 ? SL_BACKTEST[this.serviceCodes[services[0]]] : null;
    const e = (slErr ?? (single ? R.acc?.per_customer_wape_pct : R.acc?.total_monthly_wape_pct) ?? (single ? 23.3 : 4.2)) / 100;
    const labels = R.months.slice(0, hh);
    const lo = [], hi = [];
    values.forEach((v, k) => { const w = Math.min(0.95, Z80 * 1.25 * e * Math.sqrt(1 + 0.35 * k)); lo.push(Math.max(0, v * (1 - w))); hi.push(v * (1 + w)); });
    const otherShare = other ? other.values.reduce((a, b) => a + b, 0) / (values.reduce((a, b) => a + b, 0) || 1) : 0;
    return {
      labels, values, lo, hi, weeks: labels.map(this.weeksOf), radar: true, otherShare,
      method: `Radar v3: global LightGBM per customer (months 1–3), then each customer's predicted level × network seasonality${other ? "; OTHER long tail via Holt-Winters" : ""}`,
      backtest: { months: 12, mape: e, accuracy: 1 - e, kind: single ? "per customer (WAPE), rolling backtest" : slErr ? "service-level total (WAPE), rolling backtest" : "network total (WAPE), rolling backtest 1–3 months ahead" },
      note: hh < h ? `Radar v3 runs to ${f.month(labels[hh - 1])}, so the forecast stops there.` : null,
    };
  }

  /** Radar when available, otherwise the built-in Holt-Winters ensemble. */
  fcFor(metric, scope, series, h) {
    return this.radarForecast(metric, scope, h) ?? this.forecastMetric(series, h);
  }

  lineChart({ title, subtitle, series, fc, months = 24, format = "money" }) {
    let start = Math.max(0, this.nM - months);
    // An account that went quiet before the window would draw a flat line: show its whole history instead.
    if (series.every((s) => s.values.slice(start).every((v) => !v))) start = 0;
    return {
      type: "line", title, subtitle, format,
      x: [...this.labels.slice(start), ...(fc ? fc.labels : [])],
      weeks: [...this.weeks.slice(start), ...(fc ? fc.weeks : [])],
      series: series.map((s) => ({ name: s.name, values: s.values.slice(start) })),
      forecast: fc ? { start: this.nM - start, values: fc.values, lo: fc.lo, hi: fc.hi } : undefined,
    };
  }

  scopeLabel({ customer, service }) {
    return [customer && this.findCustomer(customer)?.name, service != null && service !== "" && this.services[this.findService(service)]].filter(Boolean).join(" · ") || "Total portfolio";
  }

  // ---------- tools ----------

  overview({ period = "last12" } = {}) {
    const p = this.period(period);
    const rev = sumRange(this.totalR, p.a, p.b), pcs = sumRange(this.totalP, p.a, p.b);
    const prevRev = p.prev ? sumRange(this.totalR, p.prev.a, p.prev.b) : null;
    const prevPcs = p.prev ? sumRange(this.totalP, p.prev.a, p.prev.b) : null;
    const yld = rev / pcs, prevYld = prevPcs ? prevRev / prevPcs : null;
    const rows = this.accountRows(p).sort((a, b) => b.rev - a.rev);
    const active = rows.filter((r) => r.rev > 0).length;
    const top10 = rows.slice(0, 10).reduce((s, r) => s + r.rev, 0) / rev;
    const otherRev = this.other ? sumRange(this.CR[this.other.idx], p.a, p.b) : 0;
    const mix = this.services.map((name, s) => {
      const r = sumRange(this.series("revenue", { services: [s] }), p.a, p.b), q = sumRange(this.series("pieces", { services: [s] }), p.a, p.b);
      return { name, rev: r, pcs: q, yield: this.yieldOf(r, q), share: r / rev };
    });
    const bridge = p.prev ? this.bridge(p) : null;
    const best = p.a + this.totalR.slice(p.a, p.b).indexOf(Math.max(...this.totalR.slice(p.a, p.b)));

    const data = {
      period: p.label, range: p.range,
      revenue: Math.round(rev), revenue_yoy: this.growth(rev, prevRev, p),
      pieces: Math.round(pcs), pieces_yoy: this.growth(pcs, prevPcs, p),
      revenue_per_piece: yld, revenue_per_piece_yoy: prevYld ? yld / prevYld - 1 : null,
      active_accounts: active, top10_revenue_share: top10, other_bucket_revenue_share: this.other ? otherRev / rev : null,
      service_mix: mix.map((m) => ({ service: m.name, revenue: Math.round(m.rev), pieces: Math.round(m.pcs), revenue_per_piece: m.yield, revenue_share: m.share })),
      revenue_bridge_vs_prior_year: bridge && { volume: Math.round(bridge.volume), service_mix: Math.round(bridge.mix), rate: Math.round(bridge.rate), invoice_weeks: Math.round(bridge.calendar), total_change: Math.round(bridge.total) },
      best_month: { month: this.labels[best], revenue: Math.round(this.totalR[best]) },
      growth_basis: "YoY growth is like-for-like per invoice week",
    };
    const charts = [
      { type: "stats", items: [
        { label: `Revenue · ${p.label.toLowerCase()}`, value: rev, format: "money", delta: data.revenue_yoy, deltaLabel: "YoY" },
        { label: "Pieces", value: pcs, format: "compact", delta: data.pieces_yoy, deltaLabel: "YoY" },
        { label: "Revenue per piece", value: yld, format: "rate", delta: data.revenue_per_piece_yoy, deltaLabel: "YoY" },
        { label: "Active accounts", value: active, format: "int", hint: this.other ? `+ long-tail bucket (${f.share(otherRev / rev, 0)} of revenue)` : undefined },
      ] },
      this.lineChart({ title: "Monthly revenue", subtitle: "All accounts", series: [{ name: "Revenue", values: this.totalR }], months: this.nM }),
    ];
    if (bridge) charts.push({ type: "bars", title: "What moved revenue", subtitle: `${p.range} vs. a year earlier`, metric: "change", format: "money", items: [
      { label: "Volume", value: bridge.volume, sub: "more / fewer pieces" },
      { label: "Service mix", value: bridge.mix, sub: "shift between levels" },
      { label: "Rate", value: bridge.rate, sub: "revenue per piece within a level" },
      ...(Math.abs(bridge.calendar) > Math.abs(bridge.total) * 0.02 ? [{ label: "Invoice weeks", value: bridge.calendar, sub: `${p.weeks} vs ${p.prevWeeks} weeks` }] : []),
      { label: "Total change", value: bridge.total, sub: f.pct(bridge.total / prevRev), total: true },
    ] });
    charts.push({ type: "bars", title: "By service level", subtitle: p.range, format: "money", items: mix.map((m) => ({ label: m.name, value: m.rev, sub: `${f.share(m.share, 0)} · ${f.rate(m.yield)}/pc` })) });

    const drivers = bridge ? [["volume", bridge.volume], ["rate", bridge.rate], ["service mix", bridge.mix]].sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])) : [];
    const narrative = [
      `**${f.money(rev)} revenue** over ${p.range}${data.revenue_yoy != null ? `, **${f.pct(data.revenue_yoy)}** year over year` : ""}, on ${f.compact(pcs)} pieces${data.pieces_yoy != null ? ` (${f.pct(data.pieces_yoy)})` : ""}.`,
      "",
      bridge ? `- **Main driver:** ${drivers[0][0]} (${f.money(drivers[0][1])}), then ${drivers[1][0]} (${f.money(drivers[1][1])}).` : null,
      `- **Revenue per piece:** ${f.rate(yld)}${data.revenue_per_piece_yoy != null ? `, ${f.pct(data.revenue_per_piece_yoy)} on last year` : ""}.`,
      `- **Mix:** ${mix.map((m) => `${m.name} ${f.share(m.share, 0)} of revenue at ${f.rate(m.yield)}/pc`).join("; ")}.`,
      `- **Concentration:** top 10 accounts are ${f.share(top10, 0)} of revenue${this.other ? `; the long-tail bucket is ${f.share(otherRev / rev, 0)}` : ""}.`,
    ].filter(Boolean).join("\n");
    return { title: "Portfolio overview", data, charts, narrative };
  }

  /** Price / volume / mix / calendar decomposition of revenue change vs. a year earlier. */
  bridge(p, customers = null) {
    const opt = customers ? { customers } : {};
    const scale = p.weeks / p.prevWeeks;
    let volume = 0, mix = 0, rateEff = 0, curRev = 0, prevRev = 0, curP = 0, prevP = 0;
    const per = this.services.map((_, s) => {
      const r = this.series("revenue", { ...opt, services: [s] }), q = this.series("pieces", { ...opt, services: [s] });
      const o = { r1: sumRange(r, p.a, p.b), q1: sumRange(q, p.a, p.b), r0: sumRange(r, p.prev.a, p.prev.b), q0: sumRange(q, p.prev.a, p.prev.b) };
      curRev += o.r1; prevRev += o.r0; curP += o.q1; prevP += o.q0;
      return o;
    });
    const y0 = prevP > 0 ? prevRev / prevP : 0;
    volume = (curP - prevP * scale) * y0;
    for (const o of per) {
      const ys0 = o.q0 > 0 ? o.r0 / o.q0 : 0, ys1 = o.q1 > 0 ? o.r1 / o.q1 : ys0;
      mix += o.q1 * (ys0 - y0);
      rateEff += o.q1 * (ys1 - ys0);
    }
    const calendar = prevRev * scale - prevRev;
    return { volume, mix, rate: rateEff, calendar, total: curRev - prevRev };
  }

  rank_customers({ by = "revenue", period = "last12", service, limit = 10 } = {}) {
    const p = this.period(period);
    const ss = this.serviceList(service);
    const rows = this.accountRows(p, ss);
    const total = rows.reduce((s, r) => s + r.rev, 0) + (this.other ? sumRange(ss ? this.series("revenue", { customers: [this.other.idx], services: ss }) : this.CR[this.other.idx], p.a, p.b) : 0);
    const lim = Math.max(1, Math.min(50, Number(limit) || 10));
    const minSize = total * 0.0005; // ignore tiny accounts when ranking by % or rate
    let list, title, items, metric = "value", format = "money";
    const scope = ss ? this.services[ss[0]] : "All service levels";
    if (by === "growth" || by === "decline") {
      // Gains include accounts that are new since a year ago (no prior revenue, so no % growth).
      list = rows.filter((r) => (by === "growth" ? r.change > 0 && (r.prevRev > minSize || (p.prev && r.prevRev <= 0 && r.rev > minSize * 2)) : r.change < 0 && r.prevRev > minSize)).sort((a, b) => (by === "growth" ? b.change - a.change : a.change - b.change)).slice(0, lim);
      title = by === "growth" ? "Biggest revenue gains" : "Biggest revenue declines";
      metric = "change";
      items = list.map((r) => ({ label: r.c.name, value: r.change, sub: r.growth != null ? f.pct(r.growth) : "new", ask: `Tell me about ${r.c.name}` }));
    } else if (by === "pieces") {
      list = rows.sort((a, b) => b.pcs - a.pcs).slice(0, lim);
      title = "Largest accounts by pieces"; format = "compact";
      items = list.map((r) => ({ label: r.c.name, value: r.pcs, delta: r.pcsGrowth, sub: `${f.money(r.rev)}`, ask: `Tell me about ${r.c.name}` }));
    } else if (by === "yield") {
      list = rows.filter((r) => r.rev > minSize * 4 && r.yield != null).sort((a, b) => b.yield - a.yield).slice(0, lim);
      title = "Highest revenue per piece"; format = "rate";
      items = list.map((r) => ({ label: r.c.name, value: r.yield, sub: f.money(r.rev), ask: `Tell me about ${r.c.name}` }));
    } else {
      list = rows.sort((a, b) => b.rev - a.rev).slice(0, lim);
      title = "Largest accounts by revenue";
      items = list.map((r) => ({ label: r.c.name, value: r.rev, delta: r.growth, sub: f.share(r.rev / total), ask: `Tell me about ${r.c.name}` }));
    }
    const data = {
      ranking: by, period: p.label, range: p.range, scope,
      accounts: list.map((r) => ({ customer: r.c.name, revenue: Math.round(r.rev), revenue_yoy: r.growth, revenue_change_usd: Math.round(r.change), pieces: Math.round(r.pcs), revenue_per_piece: r.yield, revenue_share: r.rev / total })),
    };
    const charts = [{ type: "bars", title, subtitle: `${scope} · ${p.range}`, metric, format, items }];
    const lead = list[0];
    const yoy = (g) => (g != null ? ` (${f.pct(g)})` : "");
    let narrative;
    if ((by === "growth" || by === "decline") && !p.prev) {
      charts.length = 0;
      narrative = `${p.label} has no year-earlier data to compare against (the data starts ${f.month(this.labels[0])}), so gains and declines can't be ranked. Try the last 12 months or a later year.`;
    } else if (!lead) { charts.length = 0; narrative = "No accounts have enough history in that scope to rank."; }
    else if (by === "growth" || by === "decline") {
      const sum = list.reduce((s, r) => s + r.change, 0);
      narrative = [
        `**${lead.c.name}** ${by === "growth" ? "added" : "lost"} the most revenue: **${f.money(Math.abs(lead.change))}**${lead.growth != null ? ` (${f.pct(lead.growth)})` : " (new account)"} vs. a year earlier.`,
        "",
        ...list.slice(1, 5).map((r) => `- **${r.c.name}**: ${f.money(r.change)}${r.growth != null ? yoy(r.growth) : " (new)"}`),
        "",
        `Together the top ${list.length} account for ${f.money(Math.abs(sum))} of ${by === "growth" ? "gains" : "losses"}.`,
      ].join("\n");
    } else if (by === "yield") {
      narrative = [`**${lead.c.name}** pays the most per piece: **${f.rate(lead.yield)}** on ${f.money(lead.rev)} of revenue.`, "", "This mostly reflects service mix; ask about pricing to compare accounts against similar-size peers on the same mix."].join("\n");
    } else {
      const top3 = list.slice(0, 3).reduce((s, r) => s + r.rev, 0) / total;
      narrative = [
        `**${lead.c.name}** is the largest account: **${by === "pieces" ? `${f.compact(lead.pcs)} pieces` : f.money(lead.rev)}** over ${p.range}${(by === "pieces" ? lead.pcsGrowth : lead.growth) != null ? ` (${f.pct(by === "pieces" ? lead.pcsGrowth : lead.growth)} YoY)` : ""}.`,
        "",
        ...list.slice(1, 5).map((r, i) => `- **#${i + 2} ${r.c.name}**: ${by === "pieces" ? `${f.compact(r.pcs)} pieces` : f.money(r.rev)}${yoy(by === "pieces" ? r.pcsGrowth : r.growth)}`),
        "",
        `The top three are ${f.share(top3, 0)} of revenue in scope.`,
      ].join("\n");
    }
    return { title, data, charts, narrative };
  }

  customer_profile({ customer } = {}) {
    const c = this.findCustomer(customer);
    if (!c) throw new Error(`No account matches "${customer}".`);
    const p = this.period("last12");
    const r = this.CR[c.idx], q = this.CP[c.idx];
    const rev = sumRange(r, p.a, p.b), pcs = sumRange(q, p.a, p.b);
    const prevRev = sumRange(r, p.prev?.a ?? 0, p.prev?.b ?? 0), prevPcs = sumRange(q, p.prev?.a ?? 0, p.prev?.b ?? 0);
    const growth = this.growth(rev, prevRev, p), pcsGrowth = this.growth(pcs, prevPcs, p);
    const yld = this.yieldOf(rev, pcs), prevYld = this.yieldOf(prevRev, prevPcs);
    const total = sumRange(this.totalR, p.a, p.b);
    const yields = this.peerYields(p, c.isOther ? null : c.band);
    const ri = this.rateIndex(c.idx, p, yields);
    const first = r.findIndex((v) => v !== 0);
    let last = r.length - 1; while (last > 0 && r[last] === 0) last--;
    const p3 = this.period("last3");
    const l3 = sumRange(r, p3.a, p3.b), ly3 = p3.prev ? sumRange(r, p3.prev.a, p3.prev.b) : 0;
    const mom = this.growth(l3, ly3, p3);
    // Same test as risk_scan: the last two months are under 10% of the prior year's monthly run-rate.
    const n = this.nM, prior12 = sumRange(r, n - 15, n - 3);
    const stopped = last < n - 2 || (prior12 > 0 && sumRange(r, n - 2, n) <= (prior12 / 12) * 0.1);
    let lastReal = last; while (stopped && prior12 > 0 && lastReal > 0 && r[lastReal] < (prior12 / 12) * 0.1) lastReal--;
    const fcR = this.fcFor("revenue", { customers: [c.idx] }, r, 6), fcP = this.fcFor("pieces", { customers: [c.idx] }, q, 6);
    const rad = this.radar?.rows.get(c.name) ?? null;
    const fcRev = fcR.values.reduce((a, b) => a + b, 0);
    const mix = this.services.map((name, s) => {
      const rr = sumRange(this.R[c.idx][s], p.a, p.b), qq = sumRange(this.P[c.idx][s], p.a, p.b);
      return { name, rev: rr, pcs: qq, yield: this.yieldOf(rr, qq), book: yields[s] };
    });
    const bridge = p.prev && prevRev > 0 ? this.bridge(p, [c.idx]) : null;
    const status = stopped ? "inactive" : first > this.nM - 13 ? "new" : mom != null && mom < -0.15 ? "declining" : mom != null && mom > 0.15 ? "growing" : "steady";

    const data = {
      customer: c.name, long_tail_bucket: c.isOther, rank_by_revenue: c.rank ?? null, of_accounts: this.accounts.length, size_band: c.band,
      first_active: this.labels[first] ?? null, last_active: this.labels[last], status,
      last12_revenue: Math.round(rev), revenue_yoy: growth, last12_pieces: Math.round(pcs), pieces_yoy: pcsGrowth,
      revenue_per_piece: yld, revenue_per_piece_yoy: yld && prevYld ? yld / prevYld - 1 : null,
      rate_vs_similar_size_peers_same_mix: ri?.index ?? null, revenue_if_at_peer_rates: ri ? Math.round(ri.book) : null,
      revenue_share: rev / total, last3_revenue_yoy: mom,
      service_mix: mix.map((m) => ({ service: m.name, revenue: Math.round(m.rev), pieces: Math.round(m.pcs), revenue_per_piece: m.yield, peer_revenue_per_piece: m.book })),
      revenue_bridge: bridge && { volume: Math.round(bridge.volume), service_mix: Math.round(bridge.mix), rate: Math.round(bridge.rate), invoice_weeks: Math.round(bridge.calendar), total: Math.round(bridge.total) },
      forecast_next6: { months: fcR.labels, revenue: fcR.values.map(Math.round), pieces: fcP.values.map(Math.round), revenue_total: Math.round(fcRev), method: fcR.method, backtest_accuracy: fcR.backtest?.accuracy ?? null, note: fcR.note ?? null },
      radar_outlook: rad && { pieces_per_day_same_months_last_year: rad.ppd_last_year, pieces_per_day_next_3_months: rad.ppd_next_3m, change_pct: rad.change_pct / 100, direction: rad.direction, confidence: rad.confidence, why: rad.reasons },
    };
    const charts = [
      { type: "stats", items: [
        { label: "Revenue · last 12 mo", value: rev, format: "money", delta: growth, deltaLabel: "YoY" },
        { label: "Pieces", value: pcs, format: "compact", delta: pcsGrowth, deltaLabel: "YoY" },
        { label: "Revenue per piece", value: yld ?? "n/a", format: yld ? "rate" : "text", hint: ri ? `${f.pct(ri.index)} vs. peers, same mix` : undefined },
        { label: c.isOther ? "Share of revenue" : "Rank by revenue", value: c.isOther ? f.share(rev / total) : `#${c.rank}`, format: "text", hint: c.isOther ? "long-tail bucket" : `${c.band} · ${f.share(rev / total, 2)} of total` },
      ] },
      this.lineChart({ title: `${c.name} · revenue`, subtitle: fcR.radar ? "Monthly, with 6-month Radar v3 forecast" : "Monthly, with 6-month forecast", series: [{ name: "Revenue", values: r }], fc: fcR }),
    ];
    const mixItems = mix.filter((m) => m.rev !== 0 || m.pcs !== 0).map((m) => ({ label: m.name, value: m.rev, sub: `${f.rate(m.yield)}/pc · peers ${f.rate(m.book)}` }));
    if (mixItems.length) charts.push({ type: "bars", title: "Service mix", subtitle: `Last 12 months · revenue per piece vs. ${c.isOther ? "named accounts" : "similar-size accounts"}`, format: "money", items: mixItems });
    const peerWord = c.isOther ? "named accounts" : "similar-size accounts";
    const statusLine = { inactive: `has **stopped shipping** (${lastReal < last ? "last regular month" : "last activity"} ${f.month(this.labels[lastReal])})`, new: `is a **new account** (since ${f.month(this.labels[first])})`, declining: "is **declining**", growing: "is **growing**", steady: "is **steady**" }[status];
    const narrative = [
      `**${c.name}** ${statusLine}: **${f.money(rev)}** revenue over the last 12 months${growth != null ? ` (${f.pct(growth)} YoY)` : ""}${c.isOther ? "" : `, #${c.rank} of ${this.accounts.length} accounts`}.`,
      "",
      mom != null ? `- **Last 3 months:** ${f.pct(mom)} vs. the same months last year.` : null,
      yld != null && pcs >= 100 ? `- **Rate:** ${f.rate(yld)} per piece${ri ? `, **${f.pct(ri.index)}** vs. ${peerWord} on the same service mix${ri.uplift > 0 ? ` (${f.money(ri.uplift)} a year below peer rates)` : ""}` : ""}.` : null,
      bridge ? `- **Revenue change:** volume ${f.money(bridge.volume)}, rate ${f.money(bridge.rate)}, mix ${f.money(bridge.mix)}.` : null,
      rad ? `- **Radar outlook (next 3 months):** ${f.int(rad.ppd_next_3m)} pieces/day vs ${f.int(rad.ppd_last_year)} a year earlier (**${f.pct(rad.change_pct / 100, 0)}**, ${rad.confidence === "high" ? "high confidence" : "watch"}). Why: ${rad.reasons}.` : null,
      status === "inactive" && /^Run-rate/.test(fcR.method) ? `- **Next 6 months:** about **${f.money(fcRev)}** at the current run-rate, unless the account comes back.` : `- **Next 6 months:** about **${f.money(fcRev)}** forecast.${fcR.note ? ` ${fcR.note}` : ""}`,
    ].filter(Boolean).join("\n");
    return { title: c.name, data, charts, narrative };
  }

  forecast({ customer, service, metric = "both", horizon = 6 } = {}) {
    const c = customer != null && customer !== "" ? this.findCustomer(customer) : null;
    if (customer && !c) throw new Error(`No account matches "${customer}".`);
    const ss = this.serviceList(service);
    const opt = { customers: c ? [c.idx] : undefined, services: ss ?? undefined };
    const r = c || ss ? this.series("revenue", opt) : this.totalR;
    const q = c || ss ? this.series("pieces", opt) : this.totalP;
    let h = Math.max(1, Math.min(18, Math.round(Number(horizon) || 6)));
    if (r.every((v) => !v) && q.every((v) => !v)) throw new Error(`${this.scopeLabel({ customer: c?.name, service })} has no revenue or pieces in the data, so there is nothing to forecast.`);
    const fcR = this.fcFor("revenue", opt, r, h), fcP = this.fcFor("pieces", opt, q, h);
    h = fcR.labels.length;
    const held = /^Run-rate/.test(fcR.method); // collapsed or too-short history: a flat run-rate, no seasonal shape
    const sum = (a) => a.reduce((x, y) => x + y, 0);
    const lyIdx = fcR.labels.map((l) => this.labels.indexOf(`${Number(l.slice(0, 4)) - 1}${l.slice(4)}`));
    const ly = (s) => (lyIdx.every((i) => i >= 0) ? lyIdx.reduce((acc, i) => acc + s[i], 0) : null);
    const revT = sum(fcR.values), pcsT = sum(fcP.values), lyR = ly(r), lyP = ly(q);
    const scope = this.scopeLabel({ customer: c?.name, service });
    const peakK = fcR.values.indexOf(Math.max(...fcR.values));
    const fiveWeek = fcR.labels.filter((_, k) => fcR.weeks[k] >= 5);
    const data = {
      scope, horizon_months: h, method: fcR.method, basis: this.invoiceWeekday >= 0 ? `per invoice week (${WD[this.invoiceWeekday]}s), times invoice weeks in each future month` : "per calendar day",
      months: fcR.labels.map((l, k) => ({ month: l, invoice_weeks: fcR.weeks[k], revenue: Math.round(fcR.values[k]), revenue_low80: Math.round(fcR.lo[k]), revenue_high80: Math.round(fcR.hi[k]), pieces: Math.round(fcP.values[k]) })),
      revenue_total: Math.round(revT), revenue_range80: [Math.round(sum(fcR.lo)), Math.round(sum(fcR.hi))], revenue_vs_same_months_last_year: lyR ? revT / lyR - 1 : null,
      pieces_total: Math.round(pcsT), pieces_vs_same_months_last_year: lyP ? pcsT / lyP - 1 : null,
      implied_revenue_per_piece: pcsT > 0 ? revT / pcsT : null,
      backtest: fcR.radar ? { model: "Radar v3", kind: fcR.backtest.kind, error: fcR.backtest.mape, baseline_same_month_last_year: /service-level/.test(fcR.backtest.kind) ? null : this.radar.accuracy.find((a) => a.model === "naive_same_month_last_year")?.[/per customer/.test(fcR.backtest.kind) ? "per_customer_wape_pct" : "total_monthly_wape_pct"] / 100 || null }
        : fcR.backtest ? { holdout_months: fcR.backtest.months, revenue_mape: fcR.backtest.mape, pieces_mape: fcP.backtest?.mape ?? null } : null,
      other_long_tail_share_of_forecast: fcR.otherShare ?? null,
      five_week_months: fiveWeek, note: fcR.note ?? null,
    };
    const revChart = this.lineChart({ title: `${scope} · revenue forecast`, subtitle: `Next ${h} months · shaded band is the 80% range`, series: [{ name: "Revenue", values: r }], fc: fcR });
    const pcsChart = this.lineChart({ title: `${scope} · pieces forecast`, subtitle: `Next ${h} months`, series: [{ name: "Pieces", values: q }], fc: fcP, format: "compact" });
    const charts = [
      { type: "stats", items: [
        { label: `Revenue · next ${h} mo`, value: revT, format: "money", delta: data.revenue_vs_same_months_last_year, deltaLabel: "vs. last year" },
        { label: "Pieces", value: pcsT, format: "compact", delta: data.pieces_vs_same_months_last_year, deltaLabel: "vs. last year" },
        { label: "Revenue per piece", value: data.implied_revenue_per_piece ?? "n/a", format: data.implied_revenue_per_piece ? "rate" : "text", hint: "implied" },
        { label: "Backtest error", value: fcR.backtest ? f.share(fcR.backtest.mape, 1) : "n/a", format: "text", hint: fcR.radar ? `Radar v3 · ${fcR.backtest.kind}` : fcR.backtest ? "6-month holdout (MAPE)" : "not enough history" },
      ] },
      ...(metric === "pieces" ? [pcsChart, revChart] : metric === "revenue" ? [revChart] : [revChart, pcsChart]),
    ];
    const narrative = [
      `**${scope}**: about **${f.money(revT)}** revenue on **${f.compact(pcsT)} pieces** over the next ${h} months (${f.range(fcR.labels[0], fcR.labels[h - 1])})${data.revenue_vs_same_months_last_year != null ? `, **${f.pct(data.revenue_vs_same_months_last_year)}** on revenue vs. the same months last year` : ""}.`,
      "",
      `- **80% range:** ${f.money(data.revenue_range80[0])} – ${f.money(data.revenue_range80[1])}.`,
      held ? null : `- **Peak month:** ${f.month(fcR.labels[peakK])} at ~${f.money(fcR.values[peakK])}${fcR.weeks[peakK] >= 5 ? " (5 invoice weeks)" : ""}.`,
      !held && fiveWeek.length && this.invoiceWeekday >= 0 ? `- **Calendar:** ${fiveWeek.map(f.month).join(", ")} ${fiveWeek.length > 1 ? "have" : "has"} five invoice weeks, so ${fiveWeek.length > 1 ? "they run" : "it runs"} about 25% above a 4-week month.` : null,
      fcR.radar ? `- **Model:** Radar v3 (LightGBM, one model across all customers). Rolling backtest error ${f.share(fcR.backtest.mape, 1)} (${fcR.backtest.kind})${data.backtest.baseline_same_month_last_year ? ` vs ${f.share(data.backtest.baseline_same_month_last_year, 1)} for same-month-last-year` : ""}.${fcR.otherShare > 0.005 ? ` The OTHER long tail (${f.share(fcR.otherShare, 0)} of this forecast) isn't modelled per customer and uses Holt-Winters.` : ""}`
        : fcR.backtest ? `- **Accuracy:** on the last 6 known months this method was off by ${f.share(fcR.backtest.mape, 1)} on average (revenue).` : null,
      fcR.note ? `- **Note:** ${fcR.note}` : null,
    ].filter(Boolean).join("\n");
    return { title: `${scope} forecast`, data, charts, narrative };
  }

  compare_customers({ customers = [], period = "last12" } = {}) {
    const found = [];
    for (const q of customers) { const c = this.findCustomer(q); if (c && !found.includes(c)) found.push(c); }
    if (found.length < 2) throw new Error("Name at least two accounts to compare.");
    const list = found.slice(0, 4);
    const p = this.period(period);
    const rows = list.map((c) => {
      const rev = sumRange(this.CR[c.idx], p.a, p.b), pcs = sumRange(this.CP[c.idx], p.a, p.b);
      const prev = p.prev ? sumRange(this.CR[c.idx], p.prev.a, p.prev.b) : 0;
      return { c, rev, pcs, growth: this.growth(rev, prev, p), yield: this.yieldOf(rev, pcs), ri: this.rateIndex(c.idx, p) };
    });
    const data = { period: p.label, range: p.range, accounts: rows.map((r) => ({ customer: r.c.name, revenue: Math.round(r.rev), revenue_yoy: r.growth, pieces: Math.round(r.pcs), revenue_per_piece: r.yield, rate_vs_similar_size_peers_same_mix: r.ri?.index ?? null })) };
    const charts = [
      this.lineChart({ title: "Monthly revenue", subtitle: this.nM - p.a > 24 ? "Monthly" : "Last 24 months", series: rows.map((r) => ({ name: r.c.name, values: this.CR[r.c.idx] })), months: Math.max(24, this.nM - p.a) }),
      { type: "table", title: "Side by side", subtitle: p.range, columns: ["Account", "Revenue", ...(p.prev ? ["YoY"] : []), "Pieces", "Rev / pc", "vs. peers"], rows: rows.map((r) => [r.c.name, f.money(r.rev), ...(p.prev ? [r.growth != null ? f.pct(r.growth) : r.rev > 0 ? "new" : "—"] : []), f.compact(r.pcs), r.yield != null ? f.rate(r.yield) : "—", r.ri && r.pcs > 0 ? f.pct(r.ri.index) : "—"]) },
    ];
    const big = [...rows].sort((a, b) => b.rev - a.rev)[0];
    const withGrowth = rows.filter((r) => r.growth != null);
    const fast = withGrowth.length >= 2 ? [...withGrowth].sort((a, b) => b.growth - a.growth)[0] : null;
    const two = rows.length === 2;
    const fastWord = fast && (fast.growth > 0 ? (two ? "growing faster" : "growing fastest") : (two ? "holding up better" : "holding up best"));
    const narrative = [
      `**${big.c.name}** is the ${two ? "larger" : "largest"} account at ${f.money(big.rev)} over ${p.range}${fast && fast.c !== big.c ? `, while **${fast.c.name}** is ${fastWord} (${f.pct(fast.growth)})` : fast ? ` and also ${fastWord} (${f.pct(fast.growth)})` : ""}.`,
      "",
      ...rows.map((r) => `- **${r.c.name}**: ${[f.money(r.rev), r.growth != null ? `${f.pct(r.growth)} YoY` : p.prev && r.rev > 0 ? "new vs. a year earlier" : null, r.yield != null ? `${f.rate(r.yield)}/pc${r.ri && r.pcs >= 100 ? ` (${f.pct(r.ri.index)} vs. peers)` : ""}` : r.rev === 0 ? "no activity in this period" : "no pieces"].filter(Boolean).join(" · ")}`),
    ].join("\n");
    return { title: "Comparison", data, charts, narrative };
  }

  seasonality({ customer, service, metric = "revenue" } = {}) {
    const c = customer ? this.findCustomer(customer) : null;
    if (customer && !c) throw new Error(`No account matches "${customer}".`);
    const ss = this.serviceList(service);
    metric = metric === "pieces" ? "pieces" : "revenue";
    const s = this.series(metric, { customers: c ? [c.idx] : undefined, services: ss ?? undefined });
    if (s.every((v) => !v)) throw new Error(`${this.scopeLabel({ customer: c?.name, service })} has no ${metric} in the data, so there is no seasonal pattern to show.`);
    // Only the months the account was active: leading and trailing zeros aren't seasonality.
    const first = Math.max(0, s.findIndex((v) => v !== 0));
    let lastM = s.length - 1; while (lastM > first && s[lastM] === 0) lastM--;
    const active = lastM - first + 1;
    const idx = calendarSeasonality(this.rate(s).slice(first, lastM + 1), this.labels.slice(first, lastM + 1));
    const names = Array.from({ length: 12 }, (_, i) => f.monthName(i).slice(0, 3));
    const peak = idx.indexOf(Math.max(...idx)), trough = idx.indexOf(Math.min(...idx));
    const next = nextLabels(this.labels[this.nM - 1], 12);
    const fiveWeek = next.filter((l) => this.weeksOf(l) >= 5);
    const scope = this.scopeLabel({ customer: c?.name, service });
    const data = {
      scope, metric, basis: "per invoice week, so calendar effects are removed",
      monthly_index: Object.fromEntries(names.map((n, i) => [n, Math.round(idx[i] * 100)])),
      peak_month: f.monthName(peak), trough_month: f.monthName(trough), peak_to_trough: idx[trough] > 0 ? idx[peak] / idx[trough] : null, months_of_history: active,
      invoice_weekday: this.invoiceWeekday >= 0 ? WD[this.invoiceWeekday] : null, five_invoice_week_months_next_12: fiveWeek,
    };
    const charts = [
      { type: "columns", title: "Seasonal pattern", subtitle: `${scope} · ${metric} per invoice week · 100 = average`, x: names, values: idx.map((v) => v * 100), baseline: 100, format: "int" },
      ...(this.invoiceWeekday >= 0 ? [{ type: "columns", title: "Invoice weeks ahead", subtitle: `${WD[this.invoiceWeekday]}s per month · next 12 months`, x: next.map(f.monthShort), values: next.map(this.weeksOf), format: "int", highlightMin: 5 }] : []),
    ];
    const narrative = [
      `**${scope}** runs strongest in **${f.monthName(peak)}** (${Math.round(idx[peak] * 100)} vs. 100 average) and weakest in **${f.monthName(trough)}** (${Math.round(idx[trough] * 100)}), measured per invoice week.`,
      "",
      this.invoiceWeekday >= 0 ? `- **Calendar matters as much as season:** invoices land on ${WD[this.invoiceWeekday]}s, so a month with five of them books ~25% more than a four-week month. Next 12 months with five: ${fiveWeek.map(f.month).join(", ")}.` : null,
      `- **Above-average months:** ${names.filter((_, i) => idx[i] > 1.03).join(", ") || "none stand out"}.`,
      active < 24 ? `- **Caution:** based on only ${active} month${active === 1 ? "" : "s"} of activity, so this is a rough pattern rather than a reliable season.` : null,
    ].filter(Boolean).join("\n");
    return { title: "Seasonality", data, charts, narrative };
  }

  breakdown({ dimension = "service", period = "last12" } = {}) {
    const p = this.period(period);
    const dim = dimension === "size" || dimension === "size_band" || dimension === "band" ? "size" : "service";
    const total = sumRange(this.totalR, p.a, p.b);
    let groups;
    if (dim === "service") groups = this.services.map((name, s) => ({ name, r: this.series("revenue", { services: [s] }), q: this.series("pieces", { services: [s] }) }));
    else {
      const bands = ["Top 10", "11–50", "51–200", "201+", ...(this.other ? ["Other (long tail)"] : [])];
      groups = bands.map((b) => { const cs = this.customers.filter((c) => c.band === b).map((c) => c.idx); return { name: b, r: this.series("revenue", { customers: cs }), q: this.series("pieces", { customers: cs }), count: b.startsWith("Other") ? null : cs.length }; });
    }
    const rows = groups.map((g) => {
      const rev = sumRange(g.r, p.a, p.b), pcs = sumRange(g.q, p.a, p.b), prev = p.prev ? sumRange(g.r, p.prev.a, p.prev.b) : 0;
      return { name: g.name, rev, pcs, share: rev / total, growth: this.growth(rev, prev, p), yield: this.yieldOf(rev, pcs), count: g.count };
    });
    const data = { dimension: dim, period: p.label, range: p.range, groups: rows.map((r) => ({ name: r.name, accounts: r.count, revenue: Math.round(r.rev), revenue_share: r.share, revenue_yoy: r.growth, pieces: Math.round(r.pcs), revenue_per_piece: r.yield })) };
    const charts = [{ type: "bars", title: dim === "service" ? "Revenue by service level" : "Revenue by account size", subtitle: p.range, format: "money", items: rows.map((r) => ({ label: r.name, value: r.rev, delta: r.growth, sub: `${f.share(r.share, 0)} · ${f.rate(r.yield)}/pc` })) }];
    const fastest = [...rows].filter((r) => r.growth != null).sort((a, b) => b.growth - a.growth)[0];
    const narrative = [
      (() => { const top = rows.slice().sort((a, b) => b.rev - a.rev)[0]; return `**${top.name}** brings in the most revenue (${f.share(top.share, 0)})${fastest ? (fastest === top ? ` and is also growing fastest (${f.pct(fastest.growth)})` : `; **${fastest.name}** is growing fastest at ${f.pct(fastest.growth)}`) : ""}.`; })(),
      "",
      ...rows.map((r) => `- **${r.name}**${r.count ? ` (${r.count} accounts)` : ""}: ${f.money(r.rev)}${r.growth != null ? ` · ${f.pct(r.growth)} YoY` : ""} · ${f.rate(r.yield)}/pc`),
    ].join("\n");
    return { title: dim === "service" ? "By service level" : "By account size", data, charts, narrative };
  }

  risk_scan({ limit = 8 } = {}) {
    const n = this.nM;
    const p3 = this.period("last3"), p12 = this.period("last12");
    const total12 = sumRange(this.totalR, p12.a, p12.b);
    const floor = total12 * 0.0003;
    const risks = [], wins = [];
    for (const c of this.accounts) {
      const r = this.CR[c.idx], q = this.CP[c.idx];
      const l3 = sumRange(r, p3.a, p3.b), ly3 = p3.prev ? sumRange(r, p3.prev.a, p3.prev.b) : 0;
      const prior12 = sumRange(r, n - 15, n - 3);
      if (prior12 < floor * 4 && ly3 < floor) continue;
      const g = this.growth(l3, ly3, p3);
      const lost = p3.prev ? ly3 * (p3.weeks / p3.prevWeeks) - l3 : 0; // quarter shortfall
      const y3 = this.yieldOf(l3, sumRange(q, p3.a, p3.b)), yly = p3.prev ? this.yieldOf(ly3, sumRange(q, p3.prev.a, p3.prev.b)) : null;
      const yChange = y3 && yly ? y3 / yly - 1 : null;
      const last2 = sumRange(r, n - 2, n);
      let signal = null;
      if (prior12 > floor * 4 && last2 <= Math.max(0, prior12 / 12) * 0.1) signal = "stopped shipping";
      else if (g != null && g < -0.2 && lost > floor) signal = "revenue down";
      else if (yChange != null && yChange < -0.1 && l3 > floor) signal = "rate erosion";
      if (signal) risks.push({ c, g, lost: signal === "stopped shipping" ? (prior12 / 12) * 3 : lost, signal, yChange, annual: (signal === "stopped shipping" ? prior12 : lost * 4) });
      else if (g != null && g > 0.25 && -lost > floor) wins.push({ c, g, gain: -lost });
    }
    risks.sort((a, b) => b.annual - a.annual);
    wins.sort((a, b) => b.gain - a.gain);
    const newAccts = this.accounts.filter((c) => { const fi = this.CR[c.idx].findIndex((v) => v !== 0); return fi > n - 13 && fi >= 0; })
      .map((c) => ({ c, l3: sumRange(this.CR[c.idx], p3.a, p3.b) })).sort((a, b) => b.l3 - a.l3).slice(0, 5);
    const atRisk = risks.reduce((s, r) => s + r.annual, 0);
    // Radar v3: who is *predicted* to move in the next 3 months (forward-looking), with SHAP reasons.
    const R = this.radar;
    let radarDown = [], radarUp = [], switchers = [];
    if (R) {
      const stopped = new Set(risks.filter((r) => r.signal === "stopped shipping").map((r) => r.c.name));
      const rpp = (c) => { const q = sumRange(this.CP[c.idx], p3.a, p3.b); return q > 0 ? sumRange(this.CR[c.idx], p3.a, p3.b) / q : 0; };
      const rows = [...R.rows.values()].map((r) => { const c = this.byName.get(r.customer); return { ...r, c, quarter: r.change_ppd * R.days3 * rpp(c) }; });
      radarDown = rows.filter((r) => r.direction === "decline" && r.confidence === "high" && !stopped.has(r.customer) && r.quarter < -floor).sort((a, b) => a.quarter - b.quarter);
      radarUp = rows.filter((r) => r.direction === "growth" && r.confidence === "high" && r.ppd_last_year > 0 && r.quarter > floor).sort((a, b) => b.quarter - a.quarter);
      switchers = R.switchers.filter((s) => this.byName.has(s.customer) && s.revenue_effect_per_year < 0);
    }
    const radarAtRisk = -radarDown.reduce((s, r) => s + r.quarter, 0);
    const data = {
      as_of: this.labels[n - 1], basis: "last 3 months vs. the same 3 months a year earlier, per invoice week",
      accounts_flagged: risks.length, annualised_revenue_at_risk: Math.round(atRisk),
      at_risk: risks.slice(0, limit).map((r) => ({ customer: r.c.name, signal: r.signal, last3_revenue_yoy: r.g, annualised_revenue_at_risk: Math.round(r.annual), rate_change_yoy: r.yChange })),
      growing_fast: wins.slice(0, limit).map((r) => ({ customer: r.c.name, last3_revenue_yoy: r.g, quarterly_gain: Math.round(r.gain) })),
      new_accounts_last12: newAccts.map((x) => ({ customer: x.c.name, last3_revenue: Math.round(x.l3) })),
      ...(R ? {
        radar_model: "Radar v3: predicted pieces per day over the next 3 months vs the same months last year, one LightGBM model across all customers, reasons from SHAP. 'high' confidence = the P10–P90 band doesn't cross zero.",
        radar_predicted_decline: radarDown.slice(0, limit).map((r) => ({ customer: r.customer, pieces_per_day_change: r.change_ppd, change_pct: r.change_pct / 100, revenue_at_risk_next_quarter: Math.round(-r.quarter), why: r.reasons })),
        radar_predicted_decline_total_next_quarter: Math.round(radarAtRisk),
        radar_predicted_growth: radarUp.slice(0, limit).map((r) => ({ customer: r.customer, pieces_per_day_change: r.change_ppd, change_pct: r.change_pct / 100, revenue_gain_next_quarter: Math.round(r.quarter), why: r.reasons })),
        leaving_service_level_1: switchers.slice(0, limit).map((s) => ({ customer: s.customer, level1_share_before: s.l1_share_before, level1_share_now: s.l1_share_now, revenue_effect_per_year: s.revenue_effect_per_year })),
      } : {}),
    };
    const radarCharts = R ? [
      { type: "stats", items: [
        { label: "Predicted to decline", value: radarDown.length, format: "int", hint: "Radar v3 · next 3 months" },
        { label: "Revenue at risk", value: radarAtRisk, format: "money", hint: "next quarter, predicted" },
        { label: "Predicted to grow", value: radarUp.length, format: "int", hint: "Radar v3 · next 3 months" },
        { label: "Leaving level 1", value: switchers.length, format: "int", hint: `${f.money(-switchers.reduce((s, x) => s + x.revenue_effect_per_year, 0))} a year` },
      ] },
      { type: "list", radar: true, title: "Predicted to decline", subtitle: "Radar v3 · next 3 months vs same months last year · revenue at risk next quarter", format: "money", rows: radarDown.slice(0, limit).map((r) => ({ label: r.customer, sub: `${f.pct(r.change_pct / 100, 0)} pieces/day · ${r.reasons.replace(/^.*next months: /, "")}`, value: -r.quarter, ask: `Tell me about ${r.customer}` })) },
      ...(radarUp.length ? [{ type: "list", title: "Predicted to grow", subtitle: "Radar v3 · next 3 months · revenue gain next quarter", format: "money", rows: radarUp.slice(0, 5).map((r) => ({ label: r.customer, sub: r.ppd_last_year >= 20 ? `${f.pct(r.change_pct / 100, 0)} pieces/day` : `new volume · ${f.int(r.ppd_next_3m)} pieces/day`, value: r.quarter, ask: `Tell me about ${r.customer}` })) }] : []),
      ...(switchers.length ? [{ type: "list", title: "Moving volume out of level 1", subtitle: "Share of pieces in level 1, last 3 months vs the 12 before · revenue effect a year", format: "money", rows: switchers.slice(0, 5).map((s) => ({ label: s.customer, sub: `${f.share(s.l1_share_before, 0)} → ${f.share(s.l1_share_now, 0)} in level 1`, value: s.revenue_effect_per_year, ask: `Tell me about ${s.customer}` })) }] : []),
    ] : [];
    const charts = [
      ...radarCharts,
      { type: "stats", items: [
        { label: "Accounts flagged", value: risks.length, format: "int" },
        { label: "Revenue at risk", value: atRisk, format: "money", hint: "annualised" },
        { label: "Share of revenue", value: f.share(atRisk / total12, 1), format: "text", hint: "last 12 months" },
        { label: "Fast growers", value: wins.length, format: "int", hint: "> +25% last 3 mo" },
      ] },
      { type: "list", title: "Needs attention", subtitle: `Annualised revenue at risk · as of ${f.month(this.labels[n - 1])}`, format: "money", rows: risks.slice(0, limit).map((r) => ({ label: r.c.name, sub: `${r.signal}${r.g != null ? ` · ${f.pct(r.g)}` : ""}`, value: r.annual, ask: `Tell me about ${r.c.name}` })) },
      ...(wins.length ? [{ type: "list", title: "Growing fast", subtitle: "Last 3 months vs. a year ago", format: "money", rows: wins.slice(0, 5).map((r) => ({ label: r.c.name, sub: f.pct(r.g), value: r.gain * 4, ask: `Tell me about ${r.c.name}` })) }] : []),
    ];
    const narrative = [
      ...(R ? [
        radarDown.length ? `**Radar v3 predicts ${radarDown.length} accounts will ship less** over the next 3 months than a year earlier, about **${f.money(radarAtRisk)}** of revenue next quarter.` : "**Radar v3 predicts no significant declines** in the next 3 months.",
        "",
        ...radarDown.slice(0, 4).map((r) => `- **${r.customer}**: ${f.pct(r.change_pct / 100, 0)} pieces/day, ~${f.money(-r.quarter)} next quarter. ${r.reasons.replace(/^.*next months: /, "Drivers: ")}.`),
        radarUp.length ? `\n**Predicted to grow:** ${radarUp.slice(0, 4).map((r) => `${r.customer} (${r.ppd_last_year >= 20 ? f.pct(r.change_pct / 100, 0) : "new volume"})`).join(", ")}.` : "",
        switchers.length ? `**Moving out of level 1:** ${switchers.slice(0, 3).map((s) => s.customer).join(", ")} (${f.money(-switchers.reduce((s, x) => s + x.revenue_effect_per_year, 0))} a year in total).` : "",
        "",
        "**Already visible in the data:**",
      ] : []),
      risks.length ? `**${risks.length} accounts** show warning signs, worth about **${f.money(atRisk)} a year** in revenue (${f.share(atRisk / total12, 1)} of the total).` : "**No accounts are flashing red** right now.",
      "",
      ...risks.slice(0, 5).map((r) => `- **${r.c.name}**: ${r.signal}${r.g != null ? ` (${f.pct(r.g)} last 3 months)` : ""}, ~${f.money(r.annual)} a year`),
      wins.length ? `\n**Growing fastest:** ${wins.slice(0, 4).map((r) => `${r.c.name} (${f.pct(r.g, 0)})`).join(", ")}.` : "",
    ].join("\n");
    return { title: "Accounts at risk", data, charts, narrative };
  }

  pricing({ service, period = "last12", limit = 8 } = {}) {
    const p = this.period(period);
    const yields = this.serviceYields(p);
    const prevYields = p.prev ? this.serviceYields({ a: p.prev.a, b: p.prev.b }) : null;
    const ss = this.serviceList(service);
    const rows = this.accounts.map((c) => {
      let actual = 0, book = 0, pcs = 0;
      const peer = this.peerYields(p, c.band);
      for (const s of ss ?? this.services.map((_, i) => i)) {
        const q = sumRange(this.P[c.idx][s], p.a, p.b);
        actual += sumRange(this.R[c.idx][s], p.a, p.b); pcs += q;
        if (peer[s] != null) book += q * peer[s];
      }
      return { c, actual, book, pcs, index: book > 0 ? actual / book - 1 : null, uplift: book - actual };
    }).filter((r) => r.book > sumRange(this.totalR, p.a, p.b) * 0.001 && r.index != null);
    const below = rows.filter((r) => r.uplift > 0).sort((a, b) => b.uplift - a.uplift);
    const above = rows.filter((r) => r.uplift < 0).sort((a, b) => a.uplift - b.uplift);
    const scope = ss ? this.services[ss[0]] : "All service levels";
    const monthlyYield = (s) => { const q = this.series("pieces", { services: [s] }); return this.series("revenue", { services: [s] }).map((v, i) => (q[i] > 0 ? v / q[i] : 0)); };
    const data = {
      period: p.label, range: p.range, scope,
      revenue_per_piece_by_service: this.services.map((name, s) => ({ service: name, now: yields[s], year_earlier: prevYields?.[s] ?? null, change: prevYields?.[s] ? yields[s] / prevYields[s] - 1 : null })),
      below_peer_rate: below.slice(0, limit).map((r) => ({ customer: r.c.name, size_band: r.c.band, rate_vs_peers_same_mix: r.index, revenue: Math.round(r.actual), gap_to_peer_rate_usd: Math.round(r.uplift) })),
      total_gap_for_listed: Math.round(below.slice(0, limit).reduce((s, r) => s + r.uplift, 0)),
      benchmark: "Peer rate = revenue per piece for each service level across accounts in the same size band (Top 10, 11–50, 51–200, 201+). The long-tail bucket is excluded.",
      note: "Gaps can reflect contract pricing but also weight, zone and surcharge mix, which this data can't see.",
    };
    const charts = [
      { type: "bars", title: "Revenue per piece by service level", subtitle: `${p.range} · vs. a year earlier`, format: "rate", items: this.services.map((name, s) => ({ label: name, value: yields[s] ?? 0, delta: prevYields?.[s] ? yields[s] / prevYields[s] - 1 : null })) },
      this.lineChart({ title: "Revenue per piece, monthly", subtitle: "By service level", series: this.services.map((name, s) => ({ name, values: monthlyYield(s) })), format: "rate", months: this.nM }),
      { type: "list", title: "Billing below peers", subtitle: `${scope} · gap to similar-size accounts' rate for the same mix, ${p.label.toLowerCase()}`, format: "money", rows: below.slice(0, limit).map((r) => ({ label: r.c.name, sub: `${f.pct(r.index)} vs. peers · ${f.money(r.actual)} revenue`, value: r.uplift, ask: `Tell me about ${r.c.name}` })) },
    ];
    const lead = below[0];
    const narrative = [
      `Revenue per piece: ${this.services.map((n, s) => `**${n} ${f.rate(yields[s])}**${prevYields?.[s] ? ` (${f.pct(yields[s] / prevYields[s] - 1)})` : ""}`).join(", ")}.`,
      "",
      lead ? `- **Largest gap${ss ? ` in ${scope}` : ""}:** ${lead.c.name} bills ${f.pct(lead.index)} vs. similar-size accounts on the same mix, about **${f.money(lead.uplift)}** over ${p.range}.` : null,
      below.length ? `- **Top ${Math.min(limit, below.length)} gaps** add up to ${f.money(data.total_gap_for_listed)}. Weight and zone mix aren't in the data, so treat this as a review list, not lost money.` : null,
      above[0] ? `- **Highest premium:** ${above[0].c.name} at ${f.pct(above[0].index)} vs. peers.` : null,
    ].filter(Boolean).join("\n");
    return { title: "Pricing", data, charts, narrative };
  }

  // ---------- views ----------

  home() {
    const ov = this.overview({ period: "last12" });
    const fcR = this.fcFor("revenue", {}, this.totalR, 6);
    const p = this.period("last12");
    const top = this.accountRows(p).sort((a, b) => b.rev - a.rev).slice(0, 6);
    const risk = this.risk_scan({ limit: 6 });
    return {
      period: p.range,
      asOf: this.labels[this.nM - 1],
      stats: ov.charts[0],
      revenue: this.lineChart({ title: "Revenue", subtitle: fcR.radar ? "Monthly · next 6 months Radar v3 forecast" : "Monthly · next 6 months forecast", series: [{ name: "Revenue", values: this.totalR }], fc: fcR, months: this.nM }),
      top: { type: "list", title: "Largest accounts", subtitle: "Revenue, last 12 months", format: "money", rows: top.map((r) => ({ label: r.c.name, sub: r.growth != null ? f.pct(r.growth) : "new", value: r.rev, ask: `Tell me about ${r.c.name}` })) },
      attention: risk.charts.find((c) => c.radar) ?? risk.charts.find((c) => c.title === "Needs attention"),
    };
  }

  customersTable() {
    const p = this.period("last12");
    return this.accountRows(p).map((r) => ({
      name: r.c.name, band: r.c.band, rank: r.c.rank, revenue: r.rev, yoy: r.growth, pieces: r.pcs, yield: r.yield,
      rateIndex: this.rateIndex(r.c.idx, p)?.index ?? null, spark: this.CR[r.c.idx].slice(-12),
    })).sort((a, b) => b.revenue - a.revenue);
  }
}

export const TOOL_NAMES = ["overview", "rank_customers", "customer_profile", "forecast", "compare_customers", "seasonality", "breakdown", "risk_scan", "pricing"];

export function runTool(analyst, name, input) {
  if (!TOOL_NAMES.includes(name)) throw new Error(`Unknown tool ${name}`);
  return analyst[name](input ?? {});
}

export { monthOf };
