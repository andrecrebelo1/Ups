"""End-to-end offline demo: data -> backtest -> forecast -> PVM/RPP bridge -> change points -> facts/prompt.

Run:  python -I starter/demo.py     (from repo root; numpy + pandas only)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import pandas as pd

from adapters import load_any
from attribution import rank_drivers
from changepoint import detect_mean_shifts
from explain import build_facts, explain
from forecast import (calendar_ols, daily_series, intervals_from_backtest, rolling_backtest,
                      seasonal_naive)
from pvm import pvm_bridge
from synth_data import make_synthetic


def main(real_csv: str | None = None):
    df = load_any(real_csv) if real_csv else make_synthetic()
    print(f"rows={len(df):,}  {df['date'].min().date()} -> {df['date'].max().date()}  (SYNTHETIC)" if not real_csv else "")

    # 1) Forecast total daily volume + honest backtest
    y = daily_series(df).set_index("date")["pieces"]
    models = {"seasonal_naive": seasonal_naive, "calendar_ols": calendar_ols}
    bt = rolling_backtest(y, models, horizon=28, n_folds=8)
    print("\nBacktest WAPE % (rolling origin, 28d horizon, 8 folds):")
    print(bt.groupby("model")[["wape", "bias"]].mean().round(2))
    horizon = pd.date_range(y.index[-1] + pd.Timedelta(days=1), periods=28)
    point = calendar_ols(y, horizon)
    band = intervals_from_backtest(point, bt.attrs["ratios"]["calendar_ols"])
    print("\nNext 28d: mean/day %.0f, 80%% band [%.0f, %.0f]" % (point.mean(), band.lo.mean(), band.hi.mean()))

    # 2) What drove the last 12 months vs the prior 12? (volume / mix / rate)
    end = df["date"].max()
    p1 = (end - pd.Timedelta(days=364), end)
    p0 = (p1[0] - pd.Timedelta(days=365), p1[0] - pd.Timedelta(days=1))
    br = pvm_bridge(df, ["segment", "service"], p0, p1)
    rb, rpp = br["revenue_bridge"], br["rpp_bridge"]
    print(f"\nRevenue bridge ($M): base {rb['rev0']/1e6:,.0f} -> {rb['rev1']/1e6:,.0f} | "
          f"volume {rb['volume']/1e6:+,.0f}  mix {rb['mix']/1e6:+,.0f}  rate {rb['rate']/1e6:+,.0f}")
    print(f"RPP: {rpp['rpp0']:.2f} -> {rpp['rpp1']:.2f} (rate {rpp['rate']:+.2f}, mix {rpp['mix']:+.2f})")

    # 2b) Order-independent (Shapley) drivers, ranked per dimension (Adtributor-style)
    print("\nTop RPP drivers (order-independent; rate = price within cell, mix = share shift):")
    for d in rank_drivers(df, ["segment", "service"], p0, p1, top_k=3):
        print(f"  by {d['dimension']:<8} total dRPP {d['total_rpp_change']:+.2f}  surprise {d['surprise']:.4f}")
        for e in d["elements"]:
            print(f"     {e['element']:<14} {e['contribution']:+.3f}  (rate {e['rate']:+.3f}, mix {e['mix']:+.3f})")

    # 3) Change points on weekly RPP and weekly volume of the declining segment
    w = df.set_index("date").groupby(pd.Grouper(freq="W"))[["pieces", "revenue"]].sum()
    rpp_w = (w["revenue"] / w["pieces"]).dropna()
    cps = detect_mean_shifts(rpp_w, min_size=8)
    print("\nRPP change points:", [(str(c['date'].date()), round(float(c['change_pct']), 1)) for c in cps])

    # 4) Facts + prompt for the LLM (inject your LLM client as llm_call)
    flags = [{"series": "weekly_rpp", "date": str(c["date"].date()), "change_pct": round(float(c["change_pct"]), 1)} for c in cps]
    facts = build_facts({"horizon_days": 28, "mean_daily_pieces": round(point.mean())}, br, flags, cps)
    res = explain(facts, llm_call=None)
    print("\n--- LLM prompt preview (first 600 chars) ---\n" + res["prompt"][:600])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
