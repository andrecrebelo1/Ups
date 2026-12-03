// Radar v3 model output (Sepehr's Pieces-at-Risk Radar) → in-memory lookup for the analyst.
// The model itself is Python (radar/radar_v3.py: one global LightGBM over all customers,
// SHAP reasons). `npm run radar` reads its CSV outputs and seals them into vault/radar.vault;
// the server attaches them to the Analyst, which then forecasts with Radar instead of Holt-Winters.
import fs from "node:fs";
import path from "node:path";
import { parseCSV } from "./importer.js";

const read = (dir, name) => {
  const file = path.join(dir, name);
  if (!fs.existsSync(file)) return null;
  const [head, ...rows] = parseCSV(fs.readFileSync(file, "utf8"));
  const cols = head.map((h) => h.trim());
  return rows.map((r) => Object.fromEntries(cols.map((c, i) => [c || "customer", r[i]])));
};
const n = (v) => (v == null || v === "" ? null : Number(v));

/** Build the sealed radar dataset from the CSVs that radar_v3.py writes. */
export function radarFromDir(dir) {
  const fc = read(dir, "forecast.csv");
  if (!fc?.length) throw new Error(`No forecast.csv in ${dir}. Run the model first (npm run radar:model).`);
  const months = [...new Set(fc.map((r) => r.month.slice(0, 7)))].sort();
  const mi = new Map(months.map((m, i) => [m, i]));
  const forecast = {};
  for (const r of fc) {
    const c = (forecast[r.customer] ??= {});
    const s = (c[r.service_level] ??= { pieces: new Array(months.length).fill(0), revenue: new Array(months.length).fill(0) });
    const k = mi.get(r.month.slice(0, 7));
    s.pieces[k] += n(r.pieces) || 0;
    s.revenue[k] += n(r.revenue) || 0;
  }
  const radar = (read(dir, "radar.csv") ?? []).map((r) => ({
    customer: r.customer, ppd_last_year: n(r.ppd_last_year), ppd_next_3m: n(r.ppd_next_3m), change_ppd: n(r.change_ppd),
    change_pct: n(r.change_pct), confidence: r.confidence, direction: r.direction, reasons: r.reasons,
  }));
  const accuracy = (read(dir, "accuracy.csv") ?? []).map((r) => ({ model: r.model, per_customer_wape_pct: n(r.per_customer_wape_pct), total_monthly_wape_pct: n(r.total_monthly_wape_pct), total_bias_pct: n(r.total_bias_pct) }));
  const switchers = (read(dir, "switchers.csv") ?? []).map((r) => ({ customer: r.customer, l1_share_before: n(r.l1_share_before), l1_share_now: n(r.l1_share_now), pieces_3m: n(r.pieces_3m), revenue_effect_per_year: n(r.revenue_effect_per_year) }));
  return { schema: "radar-1", model: "Radar v3 (global LightGBM, Huber loss, SHAP reasons)", months, forecast, radar, accuracy, switchers };
}
