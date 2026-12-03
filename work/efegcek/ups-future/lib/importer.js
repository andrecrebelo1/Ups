// CSV → vault dataset (schema 2: monthly pieces + revenue by customer × service level).
//   month, customer, pieces            (required; header names are matched loosely)
//   service_level, revenue             (optional; revenue strongly recommended)
// month may be YYYY-MM, YYYY-MM-DD (rolled up to its month) or MM/DD/YYYY.
// Credits (negative revenue) are kept as booked.

export function parseCSV(text) {
  const rows = [];
  let row = [], field = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (q) {
      if (ch === '"') { if (text[i + 1] === '"') { field += '"'; i++; } else q = false; }
      else field += ch;
    } else if (ch === '"') q = true;
    else if (ch === ",") { row.push(field); field = ""; }
    else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && text[i + 1] === "\n") i++;
      row.push(field); field = "";
      if (row.some((c) => c.trim() !== "")) rows.push(row);
      row = [];
    } else field += ch;
  }
  row.push(field);
  if (row.some((c) => c.trim() !== "")) rows.push(row);
  return rows;
}

function monthKey(s) {
  s = String(s ?? "").trim();
  let m;
  if ((m = s.match(/^(\d{4})-(\d{1,2})(?:-\d{1,2})?/))) return `${m[1]}-${m[2].padStart(2, "0")}`;
  if ((m = s.match(/^(\d{1,2})\/\d{1,2}\/(\d{4})$/))) return `${m[2]}-${m[1].padStart(2, "0")}`;
  return null;
}

const num = (s) => {
  const t = String(s ?? "").replace(/[$, ]/g, "").replace(/^\((.*)\)$/, "-$1");
  return t === "" ? NaN : Number(t);
};

function monthsBetween(a, b) {
  const out = [];
  let y = Number(a.slice(0, 4)), m = Number(a.slice(5, 7));
  const end = Number(b.slice(0, 4)) * 12 + Number(b.slice(5, 7));
  while (y * 12 + m <= end) { out.push(`${y}-${String(m).padStart(2, "0")}`); m++; if (m > 12) { m = 1; y++; } }
  return out;
}

export function datasetFromCSV(text) {
  const rows = parseCSV(text.replace(/^﻿/, ""));
  if (rows.length < 2) throw new Error("The CSV has no data rows.");
  const header = rows[0].map((h) => h.trim().toLowerCase());
  const norm = (h) => h.replace(/[^a-z]/g, "");
  const col = (...names) => header.findIndex((h) => names.some((n) => h === n || norm(h) === norm(n)));
  const ci = {
    month: col("month", "date", "period", "invoice_month", "ship_date"),
    customer: col("customer", "customer_id", "customer_name", "account", "account_name", "shipper", "client"),
    pieces: col("pieces", "packages", "volume", "pkgs", "qty", "quantity", "parcels"),
    service: col("service_level", "service", "product", "level"),
    revenue: col("revenue", "net_revenue", "charges", "net_charges", "amount", "sales"),
  };
  for (const k of ["month", "customer", "pieces"]) if (ci[k] < 0) throw new Error(`Missing a "${k}" column. Found: ${rows[0].join(", ")}`);

  const recs = [];
  let skipped = 0, min = "9999-99", max = "0000-00";
  for (let r = 1; r < rows.length; r++) {
    const row = rows[r];
    const mk = monthKey(row[ci.month]);
    const pcs = num(row[ci.pieces]);
    const rev = ci.revenue >= 0 ? num(row[ci.revenue]) : 0;
    const customer = String(row[ci.customer] ?? "").trim();
    if (!mk || !isFinite(pcs) || !customer || (ci.revenue >= 0 && !isFinite(rev))) { skipped++; continue; }
    if (mk < min) min = mk;
    if (mk > max) max = mk;
    recs.push({ mk, customer, pcs, rev, service: ci.service >= 0 ? String(row[ci.service] ?? "").trim() || "All" : "All" });
  }
  if (!recs.length) throw new Error("No valid rows (check the month and pieces columns).");
  const months = monthsBetween(min, max);
  if (months.length > 120) throw new Error("More than 10 years of months — trim the export.");
  if (months.length < 6) throw new Error("Need at least 6 months of history to analyse and forecast.");

  const services = [...new Set(recs.map((r) => r.service))].sort((a, b) => a.localeCompare(b, "en", { numeric: true }));
  const customers = [];
  const cIndex = new Map();
  for (const r of recs) if (!cIndex.has(r.customer)) { cIndex.set(r.customer, customers.length); customers.push({ name: r.customer }); }
  if (customers.length > 5000) throw new Error("More than 5,000 customers — roll the long tail into an 'OTHER' row first.");
  const mIndex = new Map(months.map((m, i) => [m, i]));
  const blank = () => customers.map(() => services.map(() => new Array(months.length).fill(0)));
  const pieces = blank(), revenue = blank();
  for (const r of recs) {
    const c = cIndex.get(r.customer), s = services.indexOf(r.service), m = mIndex.get(r.mk);
    pieces[c][s][m] += r.pcs;
    revenue[c][s][m] += r.rev;
  }
  const round2 = (v) => Math.round(v * 100) / 100;
  return {
    dataset: {
      schema: 2,
      source: "Imported CSV",
      months,
      services,
      customers,
      rows: recs.length,
      hasRevenue: ci.revenue >= 0,
      pieces: pieces.map((ps) => ps.map((a) => a.map(Math.round))),
      revenue: revenue.map((ps) => ps.map((a) => a.map(round2))),
    },
    summary: { rows: recs.length, skipped, customers: customers.length, services, from: months[0], to: months[months.length - 1], revenue: ci.revenue >= 0 },
  };
}
