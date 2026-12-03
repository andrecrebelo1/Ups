// Quick checks: vault integrity, name masking, CSV import, intent routing (incl. clarifying
// questions), every analysis tool, forecast quality and invoice-week detection.
// Runs entirely on simulated data built in memory: it never reads the vault or any CSV file.
import assert from "node:assert/strict";
import { seal, unseal } from "../lib/vault.js";
import { Analyst, TOOL_NAMES, runTool } from "../lib/engine.js";
import { Privacy } from "../lib/privacy.js";
import { planLocal } from "../lib/local.js";
import { datasetFromCSV } from "../lib/importer.js";
import { makeDemoDataset } from "./seed.js";

let passed = 0, failed = 0;
const t = (name, fn) => {
  try { fn(); passed++; console.log(`  ✓ ${name}`); }
  catch (e) { failed++; console.log(`  ✗ ${name}\n      ${String(e.message).split("\n").join("\n      ")}`); }
};

const dataset = makeDemoDataset();
const a = new Analyst(dataset);
const BAD_TEXT = /NaN|undefined|Infinity|\[object Object\]/;

t("demo dataset is deterministic and well-formed (schema 2)", () => {
  assert.deepEqual(makeDemoDataset(), dataset);
  assert.notDeepEqual(makeDemoDataset(7).pieces, dataset.pieces);
  assert.equal(dataset.schema, 2);
  assert.equal(dataset.months[0], "2024-01");
  assert.equal(dataset.months.at(-1), "2026-09");
  assert.equal(dataset.months.length, 33);
  assert.deepEqual(dataset.services, ["1", "2", "3"]);
  assert.equal(dataset.customers.length, 121);
  assert.equal(dataset.customers[0].name, "C-0001");
  assert.equal(dataset.customers.at(-1).name, "OTHER");
  for (const cube of [dataset.pieces, dataset.revenue]) {
    assert.equal(cube.length, 121);
    for (const c of cube) { assert.equal(c.length, 3); for (const s of c) assert.ok(s.length === 33 && s.every(Number.isFinite)); }
  }
  assert.ok(dataset.pieces.flat(2).every((v) => Number.isInteger(v) && v >= 0));
  assert.ok(dataset.revenue.flat(2).some((v) => v < 0), "expected a few credits (negative revenue)");
  assert.ok(a.pseudonymised && a.other && a.accounts.length === 120);
});

t("vault round-trips and rejects tampering / wrong key", () => {
  const pass = "correct horse battery staple";
  const env = seal(dataset, pass);
  assert.deepEqual(unseal(env, pass), dataset);
  assert.throws(() => unseal(env, "wrong passphrase entirely!!"));
  const bad = { ...env, data: Buffer.from(Buffer.from(env.data, "base64").map((b, i) => (i === 3 ? b ^ 1 : b))).toString("base64") };
  assert.throws(() => unseal(bad, pass));
  assert.throws(() => unseal({ ...env, tag: Buffer.alloc(16).toString("base64") }, pass));
  assert.throws(() => seal(dataset, "short"));
});

t("names are masked going out and restored coming back (incl. streamed chunks)", () => {
  const p = new Privacy(a.customers, true);
  const [c0, c2] = [a.customers[0].name, a.customers[2].name];
  const masked = p.mask(`How is ${c2} doing vs ${c0}?`);
  assert.ok(!masked.includes(c2) && !masked.includes(c0), masked);
  assert.match(masked, /CUST-003.*CUST-001/);
  const s = p.stream();
  const out = ["Account CU", "ST-0", "03 grew; CUST", "-001 too", " (CUST-0"].map((d) => s.push(d)).join("") + s.flush();
  assert.equal(out, `Account ${c2} grew; ${c0} too (CUST-0`);
  const json = p.maskJSON(runTool(a, "forecast", { customer: c2 }).data);
  assert.ok(!json.includes(c2), "forecast data leaks the name");
  assert.equal(p.unmask(p.mask(`${c2} and ${c0}`)), `${c2} and ${c0}`);
  assert.equal(new Privacy(a.customers, false).mask(c2), c2);
});

t("CSV import builds the same cube (month formats, $, credits, OTHER)", () => {
  const lines = ["Month,Customer,Service Level,Pieces,Revenue"];
  let pcs = 0, rev = 0;
  dataset.customers.forEach((c, ci) => dataset.services.forEach((sv, si) => dataset.months.forEach((m, mi) => {
    const q = dataset.pieces[ci][si][mi], r = dataset.revenue[ci][si][mi];
    if (!q && !r) return;
    pcs += q; rev += r;
    const month = mi % 3 === 0 ? `${m}-01` : mi % 3 === 1 ? m : `${m.slice(5)}/01/${m.slice(0, 4)}`;
    const money = r < 0 ? `"($${(-r).toFixed(2)})"` : `"$${r.toLocaleString("en-US", { minimumFractionDigits: 2 })}"`;
    lines.push(`${month},${c.name},${sv},${q},${money}`);
  })));
  lines.push("not-a-date,C-0001,1,5,10");
  const { dataset: ds, summary } = datasetFromCSV(lines.join("\r\n"));
  assert.equal(ds.schema, 2);
  assert.deepEqual(ds.months, dataset.months);
  assert.deepEqual(ds.services, dataset.services);
  assert.equal(summary.customers, 121);
  assert.equal(summary.skipped, 1);
  assert.equal(summary.revenue, true);
  assert.equal(ds.pieces.flat(2).reduce((x, y) => x + y, 0), pcs);
  assert.ok(Math.abs(ds.revenue.flat(2).reduce((x, y) => x + y, 0) - rev) < 1);
  assert.ok(new Analyst(ds).accounts.length === 120);
  assert.throws(() => datasetFromCSV("customer,pieces\nC-0001,5"), /month/);
});

t("Standard engine routes questions and asks back when it should", () => {
  const route = [
    ["Forecast next quarter", "forecast"],
    ["Forecast demand for the next 6 months", "forecast"],
    ["Where are we underpricing?", "pricing"],
    ["compare C-0001 vs C-0002", "compare_customers"],
    ["Which customers are growing fastest?", "rank_customers"],
    ["Who's at risk of churning?", "risk_scan"],
    ["When is our peak season?", "seasonality"],
    ["Break down revenue by service level", "breakdown"],
    ["Tell me about C-0003", "customer_profile"],
    ["How are we doing?", "overview"],
    ["Largest accounts by revenue", "rank_customers"],
  ];
  for (const [q, tool] of route) {
    const plan = planLocal(q, {}, a);
    assert.equal(plan.tool, tool, `${q} → ${JSON.stringify(plan)}`);
  }
  assert.equal(planLocal("Forecast next quarter", {}, a).input.horizon, 3);
  assert.equal(planLocal("forecast level 1 for the next 12 months", {}, a).input.horizon, 12);
  assert.deepEqual(planLocal("compare C-0001 vs C-0002", {}, a).input.customers, ["C-0001", "C-0002"]);
  const clarify = ["hi", "What's our profit margin?", "Tell me about C-9999", "Who are our best customers?", "Revenue by region"];
  for (const q of clarify) {
    const plan = planLocal(q, {}, a);
    assert.ok(plan.clarify && !plan.tool, `${q} should ask back → ${JSON.stringify(plan)}`);
    assert.ok(typeof plan.clarify.question === "string" && plan.clarify.question.length > 5, q);
    assert.ok(Array.isArray(plan.clarify.options) && plan.clarify.options.length >= 2, q);
  }
  assert.match(planLocal("Tell me about C-9999", {}, a).clarify.question, /C-9999/);
});

const sane = (name, out) => {
  assert.ok(out && typeof out.title === "string" && out.title.length > 0, `${name}: title`);
  assert.ok(typeof out.narrative === "string" && out.narrative.length > 20, `${name}: narrative`);
  assert.ok(Array.isArray(out.charts) && out.charts.length > 0 && out.charts.every((c) => c && typeof c.type === "string"), `${name}: charts`);
  assert.ok(out.data && typeof out.data === "object", `${name}: data`);
  assert.doesNotMatch(out.narrative, BAD_TEXT, `${name}: narrative`);
  assert.doesNotMatch(JSON.stringify(out.charts), BAD_TEXT, `${name}: charts`);
};

t("every tool runs via runTool and returns title, narrative and charts", () => {
  const inputs = {
    customer_profile: [{ customer: "C-0001" }, { customer: "OTHER" }, ...a.accounts.map((c) => ({ customer: c.name }))],
    compare_customers: [{ customers: ["C-0001", "C-0002"] }, { customers: ["C-0003", "C-0004", "OTHER"], period: "2025" }],
    rank_customers: ["revenue", "pieces", "growth", "decline", "yield"].map((by) => ({ by })).concat([{ by: "revenue", service: "1", period: "ytd" }]),
    forecast: [{}, { horizon: 12, service: "3" }, { customer: "C-0005", metric: "pieces" }],
    seasonality: [{}, { service: "2", metric: "pieces" }],
    breakdown: [{ dimension: "service" }, { dimension: "size", period: "all" }],
    risk_scan: [{}],
    pricing: [{}, { service: "1" }],
    overview: [{}, { period: "2025" }, { period: "ytd" }],
  };
  for (const name of TOOL_NAMES) {
    for (const input of inputs[name] ?? [{}]) sane(`${name} ${JSON.stringify(input)}`, runTool(a, name, input));
  }
  assert.throws(() => runTool(a, "customer_profile", { customer: "C-9999" }));
  assert.throws(() => runTool(a, "drop_tables", {}));
});

t("home() and customersTable() return complete views", () => {
  const h = a.home();
  assert.equal(h.asOf, "2026-09");
  assert.equal(h.stats.type, "stats");
  assert.equal(h.stats.items.length, 4);
  assert.equal(h.revenue.type, "line");
  assert.equal(h.revenue.forecast.values.length, 6);
  assert.ok(h.top.rows.length === 6 && h.top.rows.every((r) => r.value > 0));
  assert.ok(h.attention && h.attention.rows.length > 0, "demo data should flag at least one account");
  assert.doesNotMatch(JSON.stringify(h), BAD_TEXT);
  const rows = a.customersTable();
  assert.equal(rows.length, 120);
  assert.ok(rows.every((r, i) => i === 0 || rows[i - 1].revenue >= r.revenue), "sorted by revenue");
  assert.ok(rows.every((r) => r.name && r.band && r.spark.length === 12));
  assert.equal(rows[0].rank, 1);
});

t("demo storylines show up (churn, new accounts, underpricing, credits)", () => {
  const risk = runTool(a, "risk_scan", {}).data;
  assert.ok(risk.at_risk.some((r) => r.signal === "stopped shipping"), JSON.stringify(risk.at_risk));
  assert.ok(risk.new_accounts_last12.length > 0);
  assert.ok(runTool(a, "pricing", {}).data.below_peer_rate.length > 0);
  const yields = runTool(a, "pricing", {}).data.revenue_per_piece_by_service.map((s) => s.now);
  assert.ok(yields[0] > yields[1] && yields[1] > yields[2], `rev/piece by level: ${yields}`);
  assert.ok(yields.every((y, s) => Math.abs(y / [60, 24, 14][s] - 1) < 0.35), `rev/piece by level: ${yields}`);
});

t("portfolio forecast backtest is under 12% MAPE", () => {
  const bt = runTool(a, "forecast", {}).data.backtest;
  assert.ok(bt && bt.holdout_months === 6, JSON.stringify(bt));
  assert.ok(bt.revenue_mape < 0.12, `revenue MAPE ${bt.revenue_mape}`);
  assert.ok(bt.pieces_mape < 0.12, `pieces MAPE ${bt.pieces_mape}`);
});

t("invoice weekday is detected as Wednesday", () => {
  assert.equal(a.coverage().invoiceWeekday, "Wednesday");
  const fc = runTool(a, "forecast", { horizon: 12 }).data;
  assert.ok(fc.months.every((m) => m.invoice_weeks === 4 || m.invoice_weeks === 5));
  assert.ok(fc.five_week_months.includes("2026-12"));
});

console.log(`\n${passed} checks passed${failed ? `, ${failed} FAILED` : ""}`);
if (failed) process.exit(1);
