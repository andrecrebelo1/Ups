"""SIMULATED customer x service-level data (NOT UPS data). Monthly, Jan 2024 - Oct 2026.

Same shape UPS described: customer-level, split by service level 1/2/3 (1 = highest priority), with revenue per cell.
Columns: month (YYYY-MM-01), customer, service_level, pieces, revenue

Planted stories a good solution should find on its own (see PLANTED_STORIES):
  C-01 big grower, C-02 big decliner, C-03 flat volume but moves level 1 -> 3 (revenue falls),
  C-04 tiny customer x5 (huge %, immaterial), C-05 upgrades toward level 1, C-06 partial downgrade 2 -> 3,
  C-07 new customer from Jun 2025, C-08 churns after Mar 2026.

Usage:  python starter/synth_customers.py            -> writes data/cube.csv   (git-ignored)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

LEVELS = (1, 2, 3)
BASE_PRICE = {1: 17.5, 2: 12.0, 3: 8.2}  # $ per piece, before customer discount and yearly increase
SEASON_RETAIL = np.array([0.85, 0.90, 0.95, 1.00, 1.00, 0.98, 0.97, 1.00, 1.02, 1.08, 1.25, 1.45])
SEASON_FLAT = np.array([0.97, 0.98, 1.00, 1.00, 1.01, 1.00, 0.96, 0.96, 1.01, 1.03, 1.03, 1.00])
PLANTED_STORIES = {
    "C-01": "Big grower (about +35% a year)",
    "C-02": "Big decliner (glide-down, about -32% a year)",
    "C-03": "Flat volume, but moves from level 1 to level 3 (revenue falls)",
    "C-04": "Tiny customer, volume x5 (huge %, immaterial)",
    "C-05": "Upgrades from level 3 toward level 1",
    "C-06": "Partial downgrade from level 2 to level 3",
    "C-07": "New customer from Jun 2025",
    "C-08": "Churns after Mar 2026",
}


def _logistic(t, centre, width):
    return 1 / (1 + np.exp(-(t - centre) / width))


def make_customers(seed=11, n_customers=48, start="2024-01-01", end="2026-10-01") -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    months = pd.date_range(start, end, freq="MS")
    T = len(months)
    t = np.arange(T)
    moy = months.month.values - 1
    price_step = 1.045 ** (months.year.values - months.year.values[0])
    yr = t / 12
    rows = []

    def const(u):
        return np.tile(np.array(u, float), (T, 1))

    def blend(u0, u1, centre, width):
        w = _logistic(t, centre, width)[:, None]
        return (1 - w) * np.array(u0, float) + w * np.array(u1, float)

    def add(cid, vol, u, disc, retail, sigma):
        vol = vol * (SEASON_RETAIL if retail else SEASON_FLAT)[moy] * rng.lognormal(0, sigma, T)
        for j, lvl in enumerate(LEVELS):
            pcs = np.round(vol * u[:, j] * rng.lognormal(0, 0.03, T))
            price = BASE_PRICE[lvl] * disc * price_step * rng.normal(1, 0.004, T)
            rows.append(pd.DataFrame({"month": months, "customer": cid, "service_level": lvl,
                                      "pieces": pcs, "revenue": np.round(pcs * price, 2)}))

    add("C-01", 85000 * np.exp(np.log(1.35) * yr), const([.25, .40, .35]), 1.00, True, .05)
    add("C-02", 70000 * np.exp(np.log(0.68) * yr), const([.20, .40, .40]), 0.97, False, .05)
    add("C-03", 62000 * np.ones(T), blend([.55, .25, .20], [.10, .25, .65], 20, 3), 1.02, True, .05)
    add("C-04", 120 * 5 ** (t / (T - 1)), const([.10, .30, .60]), 1.00, False, .25)
    add("C-05", 24000 * np.exp(np.log(1.05) * yr), blend([.05, .25, .70], [.40, .25, .35], 26, 3), 0.95, False, .06)
    add("C-06", 52000 * np.exp(np.log(1.02) * yr), blend([.10, .60, .30], [.10, .25, .65], 22, 5), 1.00, True, .05)
    add("C-07", 30000 * np.where(t >= 17, 1 - np.exp(-(t - 17) / 5), 0), const([.20, .40, .40]), 1.00, True, .08)
    add("C-08", 38000 * np.clip(1 - (t - 20) / 6, 0, 1), const([.30, .40, .30]), 1.03, False, .06)
    for i in range(9, n_customers + 1):
        base = float(np.clip(rng.lognormal(np.log(9000), 1.0), 700, 60000))
        g = float(np.clip(rng.normal(0.03, 0.12), -0.35, 0.45))
        sigma = float(np.clip(0.05 + 0.2 / np.sqrt(base / 1000), 0.05, 0.30))
        add(f"C-{i:02d}", base * np.exp(np.log(1 + g) * yr), const(rng.dirichlet([1.5, 2.5, 3.5])),
            float(rng.uniform(0.88, 1.08)), bool(rng.random() < 0.5), sigma)
    df = pd.concat(rows, ignore_index=True)
    return df[df["pieces"] > 0].reset_index(drop=True)


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "data" / "cube.csv"
    out.parent.mkdir(exist_ok=True)
    cube = make_customers()
    cube.to_csv(out, index=False)
    print(f"wrote {out}  ({len(cube):,} rows, {cube['customer'].nunique()} customers, "
          f"{cube['month'].min():%Y-%m} to {cube['month'].max():%Y-%m}) - SIMULATED data")
