// Simulated demo data (schema 2): monthly pieces + revenue for 120 fictional accounts
// (C-0001 … C-0120) plus an OTHER long-tail bucket, across service levels 1/2/3,
// Jan 2024 – Sep 2026. Nothing here is real.
//
//   import { makeDemoDataset } from "./seed.js"   → pure, deterministic, in memory (tests use this)
//   npm run seed -- --force                       → seals it into vault/volume.vault
//
// The script REFUSES to overwrite an existing vault unless --force is passed, because that
// file usually holds your real data. (With --force the previous vault is kept as volume.vault.bak.)
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { ensurePassphrase, writeVault } from "../lib/vault.js";

function mulberry32(seed) {
  return () => {
    seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function monthList(from, to) {
  const out = [];
  let y = Number(from.slice(0, 4)), m = Number(from.slice(5, 7));
  const end = Number(to.slice(0, 4)) * 12 + Number(to.slice(5, 7));
  while (y * 12 + m <= end) { out.push(`${y}-${String(m).padStart(2, "0")}`); if (++m > 12) { m = 1; y++; } }
  return out;
}

/** Wednesdays in a month = UPS invoice weeks (invoices are dated Wednesdays in this simulation). */
function wednesdays(label) {
  const y = Number(label.slice(0, 4)), m = Number(label.slice(5, 7));
  const days = new Date(Date.UTC(y, m, 0)).getUTCDate();
  let n = 0;
  for (let d = 1; d <= days; d++) if (new Date(Date.UTC(y, m - 1, d)).getUTCDay() === 3) n++;
  return n;
}

// Volume per invoice week by calendar month (Jan..Dec): quiet Q1/summer, peak Nov/Dec.
const SEASON = [0.94, 0.95, 0.99, 0.98, 0.99, 0.97, 0.95, 0.98, 1.0, 1.03, 1.1, 1.16];
// Base revenue per piece in 2024 by service level ("1" premium … "3" ground-like).
const BASE_YIELD = [60, 24, 14];
// Typical service mix (share of pieces) before per-account variation.
const BASE_MIX = [0.08, 0.2, 0.72];
// General rate increase applied each January (2024 is the base year).
const GRI = { 2024: 0, 2025: 0.095, 2026: 0.108 };

/**
 * Build a simulated schema-2 dataset. Pure and deterministic for a given seed.
 * @param {number} [seed]
 * @param {{ accounts?: number, from?: string, to?: string }} [opt]
 */
export function makeDemoDataset(seed = 20261203, { accounts = 120, from = "2024-01", to = "2026-09" } = {}) {
  const rand = mulberry32(seed);
  const gauss = () => Math.sqrt(-2 * Math.log(Math.max(rand(), 1e-12))) * Math.cos(2 * Math.PI * rand());
  const uni = (a, b) => a + (b - a) * rand();
  const months = monthList(from, to);
  const nM = months.length;
  const services = ["1", "2", "3"];
  const nS = services.length;
  const weeks = months.map(wednesdays);
  const year = months.map((l) => Number(l.slice(0, 4)));
  const firstYear = year[0];
  const griFactor = (y, passThrough) => {
    let f = 1;
    for (let k = firstYear + 1; k <= y; k++) f *= 1 + (GRI[k] ?? 0.1) * passThrough;
    return f;
  };

  // Sizes follow a power law; codes are shuffled so C-0001 isn't automatically the largest.
  const order = Array.from({ length: accounts }, (_, i) => i);
  for (let i = order.length - 1; i > 0; i--) { const j = Math.floor(rand() * (i + 1)); [order[i], order[j]] = [order[j], order[i]]; }

  // Pick distinct accounts for the storylines.
  const pool = [...order];
  const take = (k) => pool.splice(0, k);
  const churners = take(6);      // stop shipping (two of them in the last two months)
  const newcomers = take(10);    // onboard mid-history
  const growers = take(10);      // strong growth
  const decliners = take(6);     // steady decline
  const underpriced = take(7);   // bill well below similar-size peers

  const profiles = order.map((sizeRank, i) => {
    const weekly = 26000 * (sizeRank + 1) ** -1.05 * Math.exp(0.2 * gauss());
    let w = BASE_MIX.map((b) => b * Math.exp(0.55 * gauss()));
    if (rand() < 0.12) w[0] = 0;                 // some accounts never use level 1
    const sum = w.reduce((a, b) => a + b, 0);
    const mix = w.map((v) => v / sum);
    // Bigger accounts negotiate deeper discounts.
    let price = Math.exp(0.06 * gauss()) * (1.06 - 0.035 * Math.log10(Math.max(weekly, 10)));
    if (underpriced.includes(i)) price *= uni(0.72, 0.84);
    const p = {
      weekly, mix, price, growth: 0.03 + 0.07 * gauss(), start: 0, stop: nM,
      passThrough: uni(0.7, 1.15), mixDrift: 0.08 * gauss(),
    };
    if (growers.includes(i)) { p.growth = uni(0.25, 0.55); p.accelFrom = Math.floor(uni(8, nM - 12)); }
    if (decliners.includes(i)) p.growth = uni(-0.4, -0.15);
    return p;
  });
  churners.forEach((i, k) => { profiles[i].stop = k < 2 ? nM - 2 - k :Math.floor(uni(10, nM - 6)); });
  newcomers.forEach((i, k) => { profiles[i].start = k < 5 ? Math.floor(uni(nM - 12, nM - 3)) : Math.floor(uni(6, nM - 12)); });

  const customers = [];
  const pieces = [], revenue = [];
  let rows = 0;
  const round2 = (v) => Math.round(v * 100) / 100;

  const simulate = (p, noise) => {
    const P = services.map(() => new Array(nM).fill(0));
    const R = services.map(() => new Array(nM).fill(0));
    let ar = 0;
    for (let m = 0; m < nM; m++) {
      ar = 0.6 * ar + noise.ar * gauss();
      if (m < p.start || m >= p.stop) continue;
      const g = p.accelFrom != null && m < p.accelFrom ? 0.05 : p.growth;
      const t = m / 12;
      let level = Math.exp(g * t);
      if (p.accelFrom != null && m >= p.accelFrom) level = Math.exp(0.05 * (p.accelFrom / 12) + g * (t - p.accelFrom / 12));
      const ramp = Math.min(1, 0.25 + 0.25 * (m - p.start));          // new accounts ramp over ~4 months
      const fade = p.stop < nM && m >= p.stop - 2 ? 0.5 : 1;            // churners tail off before stopping
      const base = p.weekly * level * ramp * fade * SEASON[Number(months[m].slice(5, 7)) - 1] * weeks[m] * Math.exp(ar);
      // Mix drifts slowly between levels 1/2 and 3.
      const shift = Math.exp(p.mixDrift * t);
      const mix = p.mix.map((v, s) => (s < 2 ? v * shift : v));
      const ms = mix.reduce((a, b) => a + b, 0);
      for (let s = 0; s < nS; s++) {
        const q = Math.round(base * (mix[s] / ms) * Math.exp(noise.cell * gauss()));
        if (q <= 0) continue;
        let r = q * BASE_YIELD[s] * p.price * griFactor(year[m], p.passThrough) * Math.exp(0.02 * gauss());
        if (rand() < 0.015) r -= r * uni(0.1, 1.4);                     // occasional credit / adjustment
        P[s][m] = q;
        R[s][m] = round2(r);
        rows++;
      }
    }
    return { P, R };
  };

  for (let i = 0; i < accounts; i++) {
    customers.push({ name: `C-${String(i + 1).padStart(4, "0")}` });
    const { P, R } = simulate(profiles[i], { ar: 0.05, cell: 0.06 });
    pieces.push(P);
    revenue.push(R);
  }
  // Long tail: thousands of small shippers rolled into one row; steady, slightly richer rates.
  const tailWeekly = profiles.reduce((s, p) => s + p.weekly, 0) * 0.22;
  const tail = simulate({ weekly: tailWeekly, mix: [0.07, 0.23, 0.7], price: 1.1, growth: 0.02, start: 0, stop: nM, passThrough: 1, mixDrift: 0 }, { ar: 0.015, cell: 0.015 });
  customers.push({ name: "OTHER" });
  pieces.push(tail.P);
  revenue.push(tail.R);

  return {
    schema: 2,
    source: `Simulated demo data (${accounts} fictional accounts + OTHER) — replace with your export`,
    months,
    services,
    customers,
    rows,
    hasRevenue: true,
    pieces,
    revenue,
  };
}

// ---------- CLI: npm run seed -- --force ----------
const self = fileURLToPath(import.meta.url);
if (process.argv[1] && path.resolve(process.argv[1]) === path.resolve(self)) {
  const root = path.resolve(path.dirname(self), "..");
  const file = path.join(root, "vault", "volume.vault");
  if (fs.existsSync(file) && !process.argv.includes("--force")) {
    console.error(`Refusing to overwrite ${path.relative(root, file)}: it may hold your real data.`);
    console.error("To replace it with simulated demo data anyway, run:  npm run seed -- --force");
    console.error("(the current vault is kept as volume.vault.bak)");
    process.exit(1);
  }
  const dataset = makeDemoDataset();
  const env = writeVault(file, dataset, ensurePassphrase(path.join(root, ".env")));
  const total = (cube) => cube.flat(2).reduce((a, b) => a + b, 0);
  console.log(`Sealed simulated data: ${dataset.customers.length - 1} accounts + OTHER × ${dataset.services.length} service levels × ${dataset.months.length} months (${dataset.months[0]} → ${dataset.months.at(-1)})`);
  console.log(`Pieces: ${Math.round(total(dataset.pieces)).toLocaleString("en-US")} · Revenue: $${Math.round(total(dataset.revenue)).toLocaleString("en-US")}`);
  console.log(`Vault: ${path.relative(root, file)} (${env.cipher}, scrypt) — key in .env`);
}
