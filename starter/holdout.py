"""Fair forecast bake-off between teams: hide the last N months, let every team forecast them, score all the same way.

LEADER ONLY (keep the secret file private):
    python starter/holdout.py make data/cube.csv --months 3          # writes data/train_cube.csv and data/holdout_secret.csv
    -> give teams ONLY data/train_cube.csv; they forecast the missing months (run.py CUBE OUT_DIR)
    python starter/holdout.py score outputs/t1/forecast.csv          # prints the scores (repeat for t2, t3)

Scores: WAPE (lower is better) at TOTAL, per CUSTOMER and per customer x service level, and bias %.
Each is shown for "all customers" and for "existing customers" only (customers with volume in the last 3 training months), because nobody
can predict new customers. A forecast that is missing for a customer-month counts as 0 pieces.
Files stay local (data/ is git-ignored).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent


def make(cube_path, months=3, out_dir=None):
    out = Path(out_dir) if out_dir else ROOT / "data"
    cube = pd.read_csv(cube_path, parse_dates=["month"])
    cut = cube["month"].max() - pd.DateOffset(months=months - 1)
    out.mkdir(parents=True, exist_ok=True)
    cube[cube["month"] < cut].to_csv(out / "train_cube.csv", index=False)
    cube[cube["month"] >= cut].to_csv(out / "holdout_secret.csv", index=False)
    return cut, out


def _wape(a, f):
    return float((a - f).abs().sum() / a.sum() * 100) if a.sum() else float("nan")


def score(forecast_csv, holdout_csv, train_csv=None) -> pd.DataFrame:
    hold = pd.read_csv(holdout_csv, parse_dates=["month"])
    fc = pd.read_csv(forecast_csv, parse_dates=["month"])
    fc = fc[fc["month"].isin(hold["month"].unique())]
    keys = ["month", "customer", "service_level"]
    A = hold.groupby(keys)["pieces"].sum()
    F = fc.groupby(keys)["pieces"].sum()
    idx = A.index.union(F.index)
    A, F = A.reindex(idx).fillna(0.0), F.reindex(idx).fillna(0.0)
    existing = None
    if train_csv and Path(train_csv).exists():
        tr = pd.read_csv(train_csv, parse_dates=["month"])
        existing = set(tr[tr["month"] >= tr["month"].max() - pd.DateOffset(months=2)]["customer"])
    rows = []
    for scope in ("all customers", "existing customers"):
        if scope == "existing customers":
            if existing is None:
                continue
            m = A.index.get_level_values("customer").isin(existing)
            a, f = A[m], F[m]
        else:
            a, f = A, F
        for name, g in (("Total", ["month"]), ("Customer", ["month", "customer"]), ("Customer x level", keys)):
            ag, fg = a.groupby(level=g).sum(), f.groupby(level=g).sum()
            rows.append({"scope": scope, "level": name, "wape": round(_wape(ag, fg), 1), "bias_pct": round(float((fg.sum() - ag.sum()) / ag.sum() * 100), 1)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("cube")
    m.add_argument("--months", type=int, default=3)
    m.add_argument("--out-dir", default=None, help="where to write (default data/). TEAMS: use outputs/selftest so the leader's official files are never touched")
    s = sub.add_parser("score")
    s.add_argument("forecast")
    s.add_argument("--holdout", default=str(ROOT / "data" / "holdout_secret.csv"))
    s.add_argument("--train", default=str(ROOT / "data" / "train_cube.csv"))
    a = ap.parse_args()
    if a.cmd == "make":
        cut, out = make(a.cube, a.months, a.out_dir)
        print(f"Hidden months: {cut:%Y-%m} onward. Wrote {out}/train_cube.csv (give this to teams) and {out}/holdout_secret.csv (keep private).")
    else:
        if not Path(a.forecast).exists():
            sys.exit(f"Forecast not found: {a.forecast}")
        print(score(a.forecast, a.holdout, a.train).to_string(index=False))
