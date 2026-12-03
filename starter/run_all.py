"""One command: cube -> forecast to Dec of next year -> accuracy -> signals -> department briefs.

    python starter/run_all.py                      # uses data/cube.csv (creates SIMULATED data if missing)
    python starter/run_all.py data/real_cube.csv   # your real file (stays local, never committed)
    python starter/run_all.py CUBE.csv --out outputs/t1   # write somewhere else (used by the team bake-off)

Writes (all git-ignored):  outputs/forecast.csv  outputs/accuracy.csv  outputs/signals.json
Cube columns: month (YYYY-MM-01), customer, service_level (1|2|3), pieces, revenue
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))

from customer_analysis import customer_bridge, days_in_period, movers, operating_days, switchers, watchlist  # noqa: E402
from customer_briefs import build_briefs, check_briefs  # noqa: E402
from customer_forecast import (_by_customer, accuracy_table, adjust_loop, backtest_12m, band_from_backtest,  # noqa: E402
                               forecast_cube, wape)

COLS = ["month", "customer", "service_level", "pieces", "revenue"]
ROOT = Path(__file__).resolve().parent.parent
BUCKET = "OTHER"


def load_cube(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    missing = [c for c in COLS if c not in df.columns]
    if missing:
        raise SystemExit(f"Missing columns {missing}. Expected {COLS}. Got {list(df.columns)}")
    df["month"] = pd.to_datetime(df["month"]).dt.to_period("M").dt.to_timestamp()
    df["service_level"] = df["service_level"].astype(int)
    return df[COLS]


def _records(df: pd.DataFrame, cols: list[str], nd=2):
    d = df.reset_index().rename(columns={"index": "customer"})[["customer"] + cols].round(nd)
    return json.loads(d.to_json(orient="records"))  # NaN -> null


def compute(cube: pd.DataFrame, horizon_year_offset=1) -> dict:
    origin = cube["month"].max()
    p1 = (origin - pd.DateOffset(months=11), origin)
    p0 = (p1[0] - pd.DateOffset(months=12), p1[0] - pd.DateOffset(months=1))
    br_all = customer_bridge(cube, p0, p1)
    br = br_all.drop(index=BUCKET, errors="ignore")  # the OTHER bucket is not a customer
    mv, sw = movers(br), switchers(br)
    fc_year = origin.year + horizon_year_offset
    fc = forecast_cube(cube, origin, f"{fc_year}-12-01")

    # accuracy: forecast made 12 months before the last actual month, then the monthly correction loop
    bt = backtest_12m(cube, origin - pd.DateOffset(months=12))
    acc = accuracy_table(bt)
    adj = adjust_loop(bt["A"], bt["F"])
    a1, f1, j1 = bt["A"].iloc[1:], bt["F"].iloc[1:], adj.iloc[1:]
    loop = {"customer_wape_frozen": round(wape(_by_customer(a1), _by_customer(f1)), 1),
            "customer_wape_adjusted": round(wape(_by_customer(a1), _by_customer(j1)), 1),
            "total_wape_frozen": round(wape(a1.sum(axis=1), f1.sum(axis=1)), 1),
            "total_wape_adjusted": round(wape(a1.sum(axis=1), j1.sum(axis=1)), 1)}
    last = bt["months"][-1]
    d_last = float(operating_days([last])[0])
    miss = pd.DataFrame({"actual_ppd": _by_customer(bt["A"]).loc[last] / d_last, "fc_ppd": _by_customer(bt["F"]).loc[last] / d_last}).drop(index=BUCKET, errors="ignore")
    watch = watchlist(br, miss)

    # facts -> briefs (every number traceable)
    fc_m = fc.groupby("month")[["pieces", "revenue"]].sum()
    f_days = operating_days(fc_m.index)
    fy = fc_m[fc_m.index.year == fc_year]
    last12_pcs, last12_rev = br_all["pieces1"].sum(), br_all["rev1"].sum()  # incl. OTHER: the forecast includes it
    fc_ppd = fy["pieces"].sum() / operating_days(fy.index).sum()
    ppd_m = fc_m["pieces"] / f_days
    g, d = mv["growers"], mv["decliners"]
    trap = mv["pct_trap"].iloc[0] if len(mv["pct_trap"]) else mv["by_pct"].iloc[0]
    top_sw = sw.iloc[0] if len(sw) else br.iloc[0]
    tot1, tot0 = br_all["pieces1"].sum(), br_all["pieces0"].sum()
    facts = {
        "window_months": 12, "fc_year": fc_year, "fc_ppd": round(fc_ppd), "fc_vs_last_pct": round((fy["pieces"].sum() / last12_pcs - 1) * 100, 1),
        "peak_month": ppd_m[ppd_m.index.year == fc_year].idxmax().strftime("%B"), "peak_ppd": round(float(ppd_m[ppd_m.index.year == fc_year].max())),
        "top_grower": g.index[0], "top_grower_ppd": round(float(g["d_ppd"].iloc[0])),
        "second_grower": g.index[1], "second_grower_ppd": round(float(g["d_ppd"].iloc[1])),
        "top_decliner": d.index[0], "top_decliner_ppd": round(float(d["d_ppd"].iloc[0])),
        "l1_share1": round(float(br_all["pieces1"].mul(br_all["l1_share1"]).sum() / tot1 * 100)),
        "l1_share0": round(float(br_all["pieces0"].mul(br_all["l1_share0"]).sum() / tot0 * 100)),
        "top_switcher": top_sw.name, "top_switcher_moved": round(float(top_sw["moved_ppd"])),
        "top_switcher_month_k": round(float(top_sw["switch_effect_month"]) / 1e3),
        "switch_total_month_k": round(float(br.loc[br["level_shift"] > 0.15, "switch_effect_month"].sum()) / 1e3),
        "top10_share": round(float(br["pieces1"].nlargest(10).sum() / br_all["pieces1"].sum() * 100)),
        "fc_rev_m": round(float(fy["revenue"].sum() / 1e6)), "fc_rev_vs_last_pct": round((fy["revenue"].sum() / last12_rev - 1) * 100, 1),
        "wape_total": float(acc.iloc[0]["model_wape"]), "wape_customer": float(acc.iloc[1]["model_wape"]),
        "trap_customer": trap.name, "trap_pct": round(float(trap["pct"])), "trap_ppd": round(float(abs(trap["d_ppd"]))),
    }
    briefs = build_briefs(facts)
    return {"origin": origin, "p0": p0, "p1": p1, "br": br, "movers": mv, "switchers": sw, "forecast": fc, "accuracy": acc, "loop": loop,
            "watch": watch, "facts": facts, "briefs": briefs, "verify": check_briefs(briefs, facts), "bt": bt, "adj": adj,
            "band": band_from_backtest(bt)}


def main(path=None, out_dir=None):
    cube_path = Path(path) if path else ROOT / "data" / "cube.csv"
    if not cube_path.exists():
        from synth_customers import make_customers
        print(f"{cube_path} not found: generating SIMULATED data")
        cube_path.parent.mkdir(exist_ok=True)
        make_customers().to_csv(cube_path, index=False)
    cube = load_cube(cube_path)
    r = compute(cube)
    out = Path(out_dir) if out_dir else ROOT / "outputs"
    out.mkdir(parents=True, exist_ok=True)
    r["forecast"].assign(pieces=lambda d: d["pieces"].round(1), revenue=lambda d: d["revenue"].round(2)).to_csv(out / "forecast.csv", index=False)
    r["accuracy"].to_csv(out / "accuracy.csv", index=False)
    cols = ["ppd0", "ppd1", "d_ppd", "pct", "share_of_change", "rev0", "rev1", "d_rev"]
    sw_cols = ["direction", "l1_share0", "l1_share1", "l3_share0", "l3_share1", "moved_ppd", "switch_effect_month", "d_ppd"]
    signals = {
        "periods": {"previous": [str(x.date()) for x in map(pd.Timestamp, r["p0"])], "latest": [str(pd.Timestamp(x).date()) for x in r["p1"]]},
        "movers": {k: _records(r["movers"][k], cols) for k in ("growers", "decliners", "pct_trap")},
        "switchers": _records(r["switchers"], sw_cols, 3), "watchlist": r["watch"],
        "bridge_totals": {k: round(float(r["br"][k].sum())) for k in ("volume_effect", "switch_effect", "rate_effect", "d_rev")},
        "forecast_accuracy": json.loads(r["accuracy"].to_json(orient="records")), "correction_loop": r["loop"],
        "facts": r["facts"], "briefs": r["briefs"], "brief_check": r["verify"],
    }
    (out / "signals.json").write_text(json.dumps(signals, indent=1, default=str))
    print(f"wrote {out}/forecast.csv, accuracy.csv, signals.json")
    print("\nTop growers / decliners (pieces per day):")
    for k in ("growers", "decliners"):
        print(" ", k, [(i, round(v)) for i, v in r["movers"][k]["d_ppd"].head(3).items()])
    print("Switchers:", [(i, row.direction, round(row.switch_effect_month)) for i, row in r["switchers"].head(3).iterrows()])
    print("Accuracy:\n", r["accuracy"].to_string(index=False))
    print("Correction loop:", r["loop"])
    print("Brief check:", r["verify"])
    for k, v in r["briefs"].items():
        print(f"\n[{k}] {v}")


if __name__ == "__main__":
    args, out_dir = sys.argv[1:], None
    if "--out" in args:  # python starter/run_all.py CUBE.csv --out outputs/t1
        i = args.index("--out")
        out_dir = args[i + 1]
        del args[i:i + 2]
    main(args[0] if args else None, out_dir)
