"""v2: customer-level prototype data. Runs the tested engine in starter/ on SIMULATED customers and writes data.json.

    python -I prototype/build_data.py && python -I prototype/assemble.py     # then open prototype/index.html

Everything the page shows (rankings, bridge, forecast, accuracy, briefs) is computed here; the page only draws it.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "starter"))

from customer_analysis import operating_days  # noqa: E402
from customer_forecast import _by_customer, price_per_cell, wape, wide  # noqa: E402
from run_all import compute  # noqa: E402
from synth_customers import PLANTED_STORIES, make_customers  # noqa: E402


def main():
    cube = make_customers()
    r = compute(cube)
    origin, br, fc = r["origin"], r["br"], r["forecast"]
    months = pd.date_range("2024-01-01", f"{origin.year + 1}-12-01", freq="MS")
    n_act = int((months <= origin).sum())
    days = operating_days(months)

    Y = wide(cube)
    Fw = fc.pivot_table(index="month", columns=["customer", "service_level"], values="pieces", aggfunc="sum")
    full = pd.concat([Y, Fw]).reindex(months).fillna(0.0)
    full.columns = pd.MultiIndex.from_tuples([(c, int(l)) for c, l in full.columns])
    Rw = wide(cube, "revenue")
    rev_fc = fc.groupby("month")["revenue"].sum()
    rev_total = pd.concat([Rw.sum(axis=1), rev_fc]).reindex(months).fillna(0.0)
    price = price_per_cell(cube, origin)

    fc27 = fc[fc["month"].dt.year == origin.year + 1].groupby("customer")["pieces"].sum()
    fc27_rev = fc[fc["month"].dt.year == origin.year + 1].groupby("customer")["revenue"].sum()
    customers = {}
    for c in br.index:
        row = br.loc[c]
        series = {str(l): [int(round(v)) for v in full[(c, l)].values] if (c, l) in full.columns else [0] * len(months) for l in (1, 2, 3)}
        customers[c] = {
            "ppd0": round(float(row.ppd0), 1), "ppd1": round(float(row.ppd1), 1), "d_ppd": round(float(row.d_ppd), 1),
            "pct": None if pd.isna(row.pct) else round(float(row.pct), 1),
            "rev0": round(float(row.rev0)), "rev1": round(float(row.rev1)), "d_rev": round(float(row.d_rev)),
            "sh0": [round(float(row[f"l{k}_share0"]) * 100, 1) for k in (1, 2, 3)], "sh1": [round(float(row[f"l{k}_share1"]) * 100, 1) for k in (1, 2, 3)],
            "shift": round(float(row.level_shift), 2), "moved_ppd": round(float(row.moved_ppd)), "sw_month": round(float(row.switch_effect_month)),
            "vol_eff": round(float(row.volume_effect)), "sw_eff": round(float(row.switch_effect)), "rate_eff": round(float(row.rate_effect)),
            "series": series, "price": {str(l): round(float(price.get((c, l), np.nan)), 2) if (c, l) in price.index and not np.isnan(price.get((c, l), np.nan)) else None for l in (1, 2, 3)},
            "fc_pieces": round(float(fc27.get(c, 0))), "fc_rev": round(float(fc27_rev.get(c, 0))), "last12": round(float(row.pieces1)),
        }
    order = list(br["d_ppd"].abs().sort_values(ascending=False).index)
    by_level = {str(l): [int(round(v)) for v in full.T.groupby(level=1).sum().loc[l].values] for l in (1, 2, 3)}

    # backtest: frozen forecast made 12 months before the last actual month, with the monthly correction
    bt, adj = r["bt"], r["adj"]
    A_c, F_c, J_c = _by_customer(bt["A"]), _by_customer(bt["F"]), _by_customer(adj)
    top10 = list(A_c.sum().nlargest(10).index)
    cust_err = []
    for c in top10:
        a = A_c[c].iloc[1:].sum()
        cust_err.append({"id": c, "actual": round(float(a)), "frozen_err": round(float((F_c[c].iloc[1:].sum() / a - 1) * 100), 1),
                         "adjusted_err": round(float((J_c[c].iloc[1:].sum() / a - 1) * 100), 1),
                         "frozen_wape": round(wape(A_c[c].iloc[1:], F_c[c].iloc[1:]), 1), "adjusted_wape": round(wape(A_c[c].iloc[1:], J_c[c].iloc[1:]), 1)})
    backtest = {"months": [m.strftime("%Y-%m") for m in bt["months"]], "origin": bt["origin"].strftime("%Y-%m"),
                "actual": [round(float(v)) for v in bt["A"].sum(axis=1)], "frozen": [round(float(v)) for v in bt["F"].sum(axis=1)],
                "adjusted": [round(float(v)) for v in adj.sum(axis=1)], "customers": cust_err}

    # did the engine surface the stories we planted? (we planted them, so this shows the machinery works, not accuracy on real data)
    mv, sw = r["movers"], r["switchers"]
    g3, d3 = list(mv["growers"].index[:3]), list(mv["decliners"].index[:3])
    detected = [
        {"id": "C-01", "story": PLANTED_STORIES["C-01"], "found": "C-01" in g3, "how": "Top grower in pieces per day"},
        {"id": "C-02", "story": PLANTED_STORIES["C-02"], "found": "C-02" in d3, "how": "Top-3 decliner in pieces per day"},
        {"id": "C-03", "story": PLANTED_STORIES["C-03"], "found": bool(len(sw) and sw.index[0] == "C-03" and abs(br.loc["C-03", "d_ppd"]) < 0.02 * br.loc["C-03", "ppd0"]), "how": "Costliest service switch, volume flat"},
        {"id": "C-04", "story": PLANTED_STORIES["C-04"], "found": "C-04" in list(mv["pct_trap"].index), "how": "Flagged as a percent trap"},
        {"id": "C-05", "story": PLANTED_STORIES["C-05"], "found": bool("C-05" in sw.index and sw.loc["C-05", "direction"] == "upgrade"), "how": "Listed as an upgrade"},
        {"id": "C-06", "story": PLANTED_STORIES["C-06"], "found": bool("C-06" in sw.index and sw.loc["C-06", "direction"] == "downgrade"), "how": "Listed as a downgrade"},
        {"id": "C-07", "story": PLANTED_STORIES["C-07"], "found": "C-07" in g3, "how": "Top-3 grower (new customer)"},
        {"id": "C-08", "story": PLANTED_STORIES["C-08"], "found": "C-08" in d3, "how": "Top-3 decliner (churn)"},
    ]

    f = r["facts"]
    total_pieces = [int(round(v)) for v in full.sum(axis=1).values]
    data = {
        "meta": {"origin": origin.strftime("%Y-%m"), "fc_year": f["fc_year"], "n_actual": n_act,
                 "prev": [r["p0"][0].strftime("%b %Y"), r["p0"][1].strftime("%b %Y")], "last": [r["p1"][0].strftime("%b %Y"), r["p1"][1].strftime("%b %Y")],
                 "customers": int(len(br)), "rows": int(len(cube))},
        "months": [m.strftime("%Y-%m") for m in months], "days": [int(d) for d in days],
        "total": {"pieces": total_pieces, "revenue": [round(float(v)) for v in rev_total.values], "band": round(r["band"], 4)},
        "levels": by_level, "customers": customers, "order": order,
        "movers": {"growers": list(mv["growers"].index), "decliners": list(mv["decliners"].index), "trap": list(mv["pct_trap"].index),
                   "by_pct": list(mv["by_pct"].index), "net_pct": round(mv["net_change_pct"], 1), "abs_ppd": round(mv["total_abs_change_ppd"])},
        "switchers": list(sw.index), "watch": r["watch"], "facts": f, "briefs": r["briefs"], "check": r["verify"],
        "accuracy": json.loads(r["accuracy"].to_json(orient="records")), "loop": r["loop"], "backtest": backtest,
        "bridge": {k: round(float(br[k].sum())) for k in ("volume_effect", "switch_effect", "rate_effect")} | {"d_rev": round(float(br["d_rev"].sum()))},
        "detected": detected,
    }
    out = Path(__file__).parent / "data.json"
    out.write_text(json.dumps(data, separators=(",", ":"), default=str))
    print("wrote", out, f"{out.stat().st_size / 1024:.0f} KB |", "planted stories found:", sum(d["found"] for d in detected), "of", len(detected))
    print("brief check:", r["verify"], "| loop:", r["loop"])


if __name__ == "__main__":
    main()
