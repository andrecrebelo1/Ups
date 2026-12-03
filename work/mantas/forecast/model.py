"""Standalone monthly volume forecast per customer x proxy service level (REAL data). numpy + pandas + lightgbm.

    python work/mantas/forecast/model.py cube.csv calendar.csv [outputs/forecast]
    from model import run_forecast;  res = run_forecast("cube.csv", "calendar.csv")

Two models, same direct multi-horizon setup (h = 1..3 months ahead, every feature known at the origin, no leakage):
  baseline : same month last year x (working days ratio)**0.78 x shrunk recent YoY growth
  lightgbm : one global model over all series, target log1p(pieces), quantile models give P10/P90
Backtest: train on data up to 2026-06, forecast Jul-Sep 2026 (one cutoff, no tuning).
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np
import pandas as pd
import lightgbm as lgb

H = 3
SEED = 42
FEATS = ["l_last", "l_m3", "l_m6", "l_m12", "l_ly", "l_lyprev", "yoy", "month", "h", "dr", "level"]


def load(cube_path, cal_path):
    c = pd.read_csv(cube_path, parse_dates=["month"])
    cal = pd.read_csv(cal_path)
    cal["days"] = cal["days_observed"].fillna(cal["days_rule"])
    days = dict(zip(pd.to_datetime(cal["month"] + "-01"), cal["days"]))
    Y = c.pivot_table(index=["customer", "service_level"], columns="month", values="pieces", aggfunc="sum").fillna(0.0)
    R = c.pivot_table(index=["customer", "service_level"], columns="month", values="revenue", aggfunc="sum").fillna(0.0)
    return Y, R, days


def _rows(Y, months, days, o, h):
    """Features for target month o+h, built only from columns <= o."""
    A = Y.values
    t = o + h
    tm = months[o] + pd.DateOffset(months=h)
    ly = A[:, t - 12]
    dr = (days[tm] / days[tm - pd.DateOffset(months=12)])
    r6, p6 = A[:, o - 5:o + 1].sum(1), A[:, o - 17:o - 11].sum(1)
    f = pd.DataFrame({
        "l_last": np.log1p(A[:, o]), "l_m3": np.log1p(A[:, o - 2:o + 1].mean(1)),
        "l_m6": np.log1p(A[:, o - 5:o + 1].mean(1)), "l_m12": np.log1p(A[:, o - 11:o + 1].mean(1)),
        "l_ly": np.log1p(ly), "l_lyprev": np.log1p(A[:, o - 12]), "yoy": (r6 + 1) / (p6 + 1),
        "month": tm.month, "h": h, "dr": dr, "level": Y.index.get_level_values(1).astype(int)}, index=Y.index)
    g = np.clip(r6 / np.maximum(p6, 1), 0.5, 2.0)
    w = (r6 + p6) / (r6 + p6 + 20000.0)
    f["baseline"] = ly * dr ** 0.78 * (1 + w * (g - 1))
    f["target_month"] = tm
    return f


def train(Y, months, days, last_idx):
    rows = []
    for o in range(17, last_idx):
        for h in range(1, H + 1):
            if o + h <= last_idx:
                f = _rows(Y, months, days, o, h)
                f["y"] = Y.values[:, o + h]
                rows.append(f)
    d = pd.concat(rows)
    X, y = d[FEATS], np.log1p(d["y"].clip(lower=0))
    p = dict(learning_rate=0.05, num_leaves=31, min_data_in_leaf=50, bagging_fraction=0.8, bagging_freq=1,
             feature_fraction=0.9, seed=SEED, verbose=-1, deterministic=True, num_threads=1)
    ds = lambda: lgb.Dataset(X, y, free_raw_data=False)
    return {"mid": lgb.train({**p, "objective": "regression"}, ds(), 400),
            "p10": lgb.train({**p, "objective": "quantile", "alpha": 0.1}, ds(), 400),
            "p90": lgb.train({**p, "objective": "quantile", "alpha": 0.9}, ds(), 400)}


def predict(m, Y, months, days, o):
    out = []
    for h in range(1, H + 1):
        f = _rows(Y, months, days, o, h)
        for k, mdl in m.items():
            f[k] = np.expm1(mdl.predict(f[FEATS])).clip(min=0)
        out.append(f)
    return pd.concat(out)


def wape(a, f):
    return float(np.abs(np.asarray(a) - np.asarray(f)).sum() / np.asarray(a).sum())


def run_forecast(cube_path="cube.csv", cal_path="calendar.csv", out_dir="outputs/forecast", cutoff="2026-06-01"):
    Y, R, days = load(cube_path, cal_path)
    months = list(Y.columns)
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)

    # ---- backtest: train only on months <= cutoff, forecast the next 3 ----
    ci = months.index(pd.Timestamp(cutoff))
    mb = train(Y, months, days, ci)
    bt = predict(mb, Y, months, days, ci).reset_index()
    bt["actual"] = [Y.loc[(c, l), t] for c, l, t in zip(bt.customer, bt.service_level, bt.target_month)]
    acc = {"cutoff": cutoff, "months": [str(x.date()) for x in sorted(bt.target_month.unique())], "data": "REAL"}
    for name, col in [("baseline", "baseline"), ("lightgbm", "mid")]:
        tot = bt.groupby("target_month")[["actual", col]].sum()
        cus = bt[bt.customer != "OTHER"].groupby(["customer", "target_month"])[["actual", col]].sum()
        acc[name] = {"total_wape": wape(tot.actual, tot[col]), "total_bias": float(tot[col].sum() / tot.actual.sum() - 1),
                     "customer_wape": wape(cus.actual, cus[col]),
                     "customer_level_wape": wape(bt.loc[bt.customer != "OTHER", "actual"], bt.loc[bt.customer != "OTHER", col])}
    acc["winner_total"] = min(("baseline", "lightgbm"), key=lambda k: acc[k]["total_wape"])
    acc["target_total_wape"] = 0.042
    acc["pass"] = acc[acc["winner_total"]]["total_wape"] < 0.042
    bt.rename(columns={"mid": "lightgbm"})[["customer", "service_level", "target_month", "actual", "baseline", "lightgbm", "p10", "p90"]] \
        .to_csv(out / "backtest.csv", index=False)
    (out / "accuracy.json").write_text(json.dumps(acc, indent=2))

    # ---- final: train on everything, forecast the next 3 months ----
    li = len(months) - 1
    mf = train(Y, months, days, li)
    for k, mdl in mf.items():
        mdl.save_model(str(out / f"lgbm_{k}.txt"))
    fc = predict(mf, Y, months, days, li).reset_index()
    last3 = months[-3:]
    rpp = (R[last3].sum(1) / Y[last3].sum(1).replace(0, np.nan)).rename("expected_rpp")
    fc = fc.merge(rpp, left_on=["customer", "service_level"], right_index=True, how="left")
    fc["model"] = acc["winner_total"]
    fc["forecast"] = np.where(fc.model == "lightgbm", fc["mid"], fc["baseline"])
    fc["expected_revenue"] = fc["forecast"] * fc["expected_rpp"].fillna(0)
    fc = fc.drop(columns=["month"]).rename(columns={"target_month": "month", "mid": "lightgbm"})[
        ["month", "customer", "service_level", "forecast", "p10", "p90", "baseline", "lightgbm", "expected_rpp", "expected_revenue", "model"]]
    fc["month"] = fc["month"].dt.strftime("%Y-%m-01")
    fc.to_csv(out / "forecast.csv", index=False)
    return {"forecast": fc, "backtest": bt, "accuracy": acc}


if __name__ == "__main__":
    a = sys.argv[1:]
    r = run_forecast(*a)
    print(json.dumps(r["accuracy"], indent=2))
