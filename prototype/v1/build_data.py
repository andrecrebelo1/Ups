"""Runs the tested starter engine and exports everything the prototype UI shows to data.json.

Usage (repo root):  python -I prototype/build_data.py && python -I prototype/assemble.py
All numbers come from starter/ (synthetic data, NOT UPS data). The briefing text is a deterministic
TEMPLATE (no LLM) and is checked with explain.verify_numbers, exactly like the LLM path would be.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "starter"))

from attribution import aggregate_by, revenue_shapley, rpp_shapley  # noqa: E402
from changepoint import detect_mean_shifts  # noqa: E402
from explain import _numbers, verify_numbers  # noqa: E402
from forecast import calendar_ols, daily_series, rolling_backtest, seasonal_naive  # noqa: E402
from synth_data import make_synthetic  # noqa: E402

H = 28
SHOCKS = [0, 10, 20, 30]  # "largest account cuts X% from today" (scenario on the forecast)
PLANTED = [
    ("2024-01-01", "Annual rate increase"), ("2025-01-01", "Annual rate increase"),
    ("2025-03-01", "Fuel-surcharge shock starts"), ("2025-10-01", "Fuel-surcharge shock ends"),
    ("2026-01-01", "Annual rate increase"),
]
LABEL = {"large_account": "Large accounts", "smb": "Small business", "healthcare": "Healthcare", "b2c_other": "Other B2C",
         "ground": "Ground", "air": "Air", "ground_saver": "Ground Saver"}


def r(x, n=2):
    return round(float(x), n)


def main():
    df = make_synthetic()
    end = df["date"].max()
    horizon = pd.date_range(end + pd.Timedelta(days=1), periods=H)
    ly_start, ly_end = horizon[0] - pd.Timedelta(days=364), horizon[-1] - pd.Timedelta(days=364)

    # ---- forecasts per segment (bottom-up) ----
    seg_daily = daily_series(df, ["segment"])
    seg_fc = {s: calendar_ols(g.set_index("date")["pieces"], horizon) for s, g in seg_daily.groupby("segment")}

    # ---- honest backtest on TOTAL daily volume + weekly error ratios for the band ----
    y = daily_series(df).set_index("date")["pieces"]
    bt = rolling_backtest(y, {"seasonal_naive": seasonal_naive, "calendar_model": calendar_ols}, horizon=H, n_folds=12)
    wape = bt.groupby("model")["wape"].mean().round(2).to_dict()
    bias = bt.groupby("model")["bias"].mean().round(2).to_dict()
    ratios = []
    for k in range(12, 0, -1):
        cut = len(y) - H - (k - 1) * H
        tr, te = y.iloc[:cut], y.iloc[cut:cut + H]
        p = calendar_ols(tr, te.index)
        ratios += [te.values[i * 7:(i + 1) * 7].sum() / p.values[i * 7:(i + 1) * 7].sum() for i in range(4)]
    q10, q90 = np.quantile(ratios, [0.10, 0.90])
    covered = float(np.mean([(q10 <= x <= q90) for x in ratios]))

    # ---- cell structure from the last 28 days (service split + RPP held constant: stated assumption) ----
    last = df[df["date"] > end - pd.Timedelta(days=H)].groupby(["segment", "service"])[["pieces", "revenue"]].sum()
    rpp_cell = last["revenue"] / last["pieces"]
    share_cell = last["pieces"] / last.groupby(level=0)["pieces"].transform("sum")
    df_ly = df[(df["date"] >= ly_start) & (df["date"] <= ly_end)]

    # ---- history in 7-day buckets (26 weeks) ----
    hist = []
    for i in range(25, -1, -1):
        b1 = end - pd.Timedelta(days=7 * i)
        b0 = b1 - pd.Timedelta(days=6)
        hist.append({"label": b0.strftime("%b %d"), "pieces": float(y[b0:b1].sum())})

    scenarios = {}
    for s in SHOCKS:
        rows = []
        pt_total = np.zeros(H)
        for seg, fc in seg_fc.items():
            f = fc * (1 - s / 100) if seg == "large_account" else fc
            pt_total += f.values
            for svc in ["ground", "air", "ground_saver"]:
                pcs = f * share_cell[(seg, svc)]
                rows.append(pd.DataFrame({"date": horizon, "segment": seg, "service": svc, "pieces": pcs.values,
                                          "revenue": (pcs * rpp_cell[(seg, svc)]).values}))
        fut = pd.concat(rows, ignore_index=True)
        comb = pd.concat([df_ly, fut], ignore_index=True)
        p0, p1 = (ly_start, ly_end), (horizon[0], horizon[-1])
        rpp_t = rpp_shapley(comb, ["segment", "service"], p0, p1)
        rev_t = revenue_shapley(comb, ["segment", "service"], p0, p1)
        V0, V1 = rpp_t["pieces0"].sum(), rpp_t["pieces1"].sum()
        rpp_ly, rpp_fc, d_rpp = rpp_t.attrs["rpp0"], rpp_t.attrs["rpp1"], rpp_t.attrs["total"]
        rate, mix = rpp_t["rate"].sum(), rpp_t["mix"].sum()
        vol_pct = (V1 / V0 - 1) * 100
        rev_d = rev_t["delta"].sum()
        dims = {}
        for dim in ["segment", "service"]:
            t = aggregate_by(rpp_t, dim)  # same finest-grain cells -> every view sums to the same rate/mix
            dims[dim] = [{"name": LABEL[i], "key": i, "rate": r(x.rate, 3), "mix": r(x.mix, 3), "contribution": r(x.contribution, 3),
                          "pieces0": r(x.pieces0, 0), "pieces1": r(x.pieces1, 0), "rpp0": r(x.rpp0), "rpp1": r(x.rpp1),
                          "vol_pct": r((x.pieces1 / x.pieces0 - 1) * 100, 1) if x.pieces0 > 0 else None}
                         for i, x in t.iterrows()]
        segs = dims["segment"]
        top2 = segs[:2]
        decl = min(segs, key=lambda e: e["vol_pct"])
        grow = max(segs, key=lambda e: e["vol_pct"])
        price_share = rate / d_rpp * 100 if d_rpp else 0
        mix_share = mix / d_rpp * 100 if d_rpp else 0
        facts = {
            "horizon_days": H, "volume_change_pct": r(vol_pct, 1), "rpp_ly": r(rpp_ly), "rpp_fc": r(rpp_fc), "rpp_delta": r(d_rpp),
            "price_share_pct": round(price_share), "mix_share_pct": round(mix_share),
            "top1_contribution": r(top2[0]["contribution"]), "top2_contribution": r(top2[1]["contribution"]),
            "rev_delta_musd": r(rev_d / 1e6, 1), "rev_volume_musd": r(rev_t["volume_effect"].sum() / 1e6, 1),
            "rev_rate_musd": r(rev_t["rate_effect"].sum() / 1e6, 1),
            "decl_vol_pct": r(decl["vol_pct"], 1), "grow_vol_pct": r(grow["vol_pct"], 1), "grow_rpp": r(grow["rpp1"]),
        }
        direction = "more" if vol_pct >= 0 else "fewer"
        briefing = (
            f"Over the next {H} days we expect {abs(facts['volume_change_pct'])}% {direction} pieces than the same days last year, "
            f"while revenue per piece moves {facts['rpp_delta']:+.2f} to ${facts['rpp_fc']:.2f} (from ${facts['rpp_ly']:.2f}). "
            f"Of that change in revenue per piece, {facts['price_share_pct']}% is price (the same services earning more) and "
            f"{facts['mix_share_pct']}% is mix (volume shifting between segments and services). "
            f"The biggest movers are {top2[0]['name']} ({facts['top1_contribution']:+.2f} per piece) and {top2[1]['name']} ({facts['top2_contribution']:+.2f} per piece). "
            f"Revenue is expected to change by {facts['rev_delta_musd']:+.1f} $M: volume {facts['rev_volume_musd']:+.1f} $M and rate {facts['rev_rate_musd']:+.1f} $M."
        )
        actions = [
            {"owner": "Operations",
             "action": f"Plan for {abs(facts['decl_vol_pct'])}% {'fewer' if decl['vol_pct'] < 0 else 'more'} pieces from {decl['name']} over the next {H} days; review sort and route capacity where that volume sits.",
             "trigger": "Re-plan if weekly volume stays below the lower edge of the band for two weeks."},
            {"owner": "Finance",
             "action": f"Treat the {facts['mix_share_pct']}% mix-driven part of the revenue-per-piece change as fragile; count the {facts['price_share_pct']}% price-driven part as durable only after checking customer response.",
             "trigger": "Review when the share of volume in the lowest-yield service moves by more than a few points."},
            {"owner": "Marketing",
             "action": f"{grow['name']} volume is {facts['grow_vol_pct']:+.1f}% at ${facts['grow_rpp']:.2f} per piece: prioritise acquisition and retention there.",
             "trigger": "Revisit when its volume growth fades or its revenue per piece falls below the network average."},
        ]
        text = briefing + " " + " ".join(a["action"] for a in actions)
        bad = verify_numbers(text, facts)
        # weekly forecast buckets
        weeks = []
        base_wk = [float(sum(seg_fc[k].values[i * 7:(i + 1) * 7].sum() for k in seg_fc)) for i in range(4)]
        for i in range(4):
            pt = float(pt_total[i * 7:(i + 1) * 7].sum())
            weeks.append({"label": horizon[i * 7].strftime("%b %d"), "point": pt, "lo": pt * q10, "hi": pt * q90, "baseline": base_wk[i]})
        scenarios[str(s)] = {
            "shock": s, "facts": facts, "briefing": briefing, "actions": actions,
            "verify": {"numbers_checked": len(_numbers(text)), "ungrounded": bad},
            "waterfall": {"start": r(rpp_ly), "rate": r(rate), "mix": r(mix), "end": r(rpp_fc)},
            "revenue_bridge_musd": {"volume": facts["rev_volume_musd"], "rate": facts["rev_rate_musd"], "delta": facts["rev_delta_musd"]},
            "dims": dims, "weeks": weeks, "volume_change_pct": facts["volume_change_pct"],
            "total_pieces": {"ly": r(V0, 0), "fc": r(V1, 0)},
        }

    # ---- RPP radar: weekly RPP, change points, per-flag price/mix split, planted-event check ----
    w = df.set_index("date").groupby(pd.Grouper(freq="W"))[["pieces", "revenue"]].sum()
    rpp_w = (w["revenue"] / w["pieces"]).dropna()
    cps = detect_mean_shifts(rpp_w, min_size=8)
    flags = []
    for c in cps:
        d = c["date"]
        a0, a1 = d - pd.Timedelta(days=62), d - pd.Timedelta(days=7)
        b0, b1 = d - pd.Timedelta(days=6), d - pd.Timedelta(days=6) + pd.Timedelta(days=55)
        t = rpp_shapley(df, ["segment", "service"], (a0, a1), (b0, b1))
        ts = rpp_shapley(df, ["segment"], (a0, a1), (b0, b1))
        top = ts.iloc[0]
        flags.append({"date": (d - pd.Timedelta(days=6)).strftime("%Y-%m-%d"), "idx": int(list(rpp_w.index).index(d)),
                      "change_pct": r(c["change_pct"], 1), "rate": r(t["rate"].sum(), 3), "mix": r(t["mix"].sum(), 3),
                      "total": r(t.attrs["total"], 3), "top_segment": LABEL[ts.index[0]], "top_contribution": r(top["contribution"], 3)})

    data = {
        "meta": {"data_end": end.strftime("%Y-%m-%d"), "horizon_days": H, "rows": int(len(df)),
                 "ly_window": [ly_start.strftime("%b %d"), ly_end.strftime("%b %d")]},
        "backtest": {"wape": wape, "bias": bias, "folds": 12, "horizon_days": H, "band": "80%", "band_coverage_in_sample": r(covered * 100, 0)},
        "history": hist, "scenarios": scenarios,
        "radar": {"labels": [d.strftime("%Y-%m-%d") for d in rpp_w.index], "rpp": [r(v, 3) for v in rpp_w.values], "flags": flags,
                  "planted": [{"date": d, "name": n} for d, n in PLANTED]},
    }
    out = Path(__file__).parent / "data.json"
    out.write_text(json.dumps(data, separators=(",", ":")))
    print("wrote", out, f"{out.stat().st_size/1024:.1f} KB")
    for k, v in scenarios.items():
        print(f"shock {k:>2}%: vol {v['facts']['volume_change_pct']:+.1f}%  RPP {v['facts']['rpp_ly']:.2f}->{v['facts']['rpp_fc']:.2f} "
              f"(price {v['facts']['price_share_pct']}% / mix {v['facts']['mix_share_pct']}%)  verify={v['verify']}")
    print("backtest WAPE", wape, "bias", bias, "| band in-sample coverage", r(covered * 100, 0))
    print("flags:", [(f["date"], f["change_pct"], f["rate"], f["mix"], f["top_segment"]) for f in flags])


if __name__ == "__main__":
    main()
