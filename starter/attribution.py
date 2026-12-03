"""Order-independent (Shapley-style) RPP / revenue bridges + Adtributor-style driver ranking.

Why: the plain bridge in pvm.py depends on the order of decomposition (price-first vs
volume-first gives different splits). Averaging both orders (the 2-factor Shapley value)
removes that debate in Q&A, and the parts still sum EXACTLY to the total change.

Per cell i (segment, service, ...), with share s_i = pieces_i / total pieces and cell RPP p_i:

    RPP     = sum_i s_i * p_i
    rate_i  = (p1_i - p0_i) * (s0_i + s1_i) / 2     # same product earns more/less
    mix_i   = (s1_i - s0_i) * ((p0_i + p1_i) / 2 - Pavg)   # share moved toward high/low-RPP cells
                                                           # Pavg = (RPP0 + RPP1) / 2; centering keeps signs intuitive:
                                                           # LOSING a below-average-RPP cell gives mix > 0.
                                                           # Totals unchanged because sum_i (s1_i - s0_i) = 0.
    sum_i (rate_i + mix_i) == RPP1 - RPP0           # exact (tested)

    revenue: volume_i = (V1_i - V0_i) * (p0_i + p1_i) / 2
             rate_i   = (p1_i - p0_i) * (V0_i + V1_i) / 2
             sum_i (volume_i + rate_i) == Rev1 - Rev0

Cells missing in one period reuse the other period's RPP (so they land in `mix`, not `rate`).

rank_drivers() is a simplified Adtributor (Microsoft Research, NSDI 2014): per dimension,
report the few elements that explain most of the change ("explanatory power") and score how
much the dimension's share distribution moved ("surprise", Jensen-Shannon divergence).
Attribution is ACCOUNTING, not causality - label drivers "associated with".
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _period(df: pd.DataFrame, by: list[str], start, end) -> pd.DataFrame:
    m = (df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))
    return df.loc[m].groupby(by)[["pieces", "revenue"]].sum()


def _aligned(df, by, p0, p1):
    a, b = _period(df, by, *p0), _period(df, by, *p1)
    idx = a.index.union(b.index)
    a, b = a.reindex(idx).fillna(0.0), b.reindex(idx).fillna(0.0)
    pr0 = a["revenue"] / a["pieces"].where(a["pieces"] > 0)
    pr1 = b["revenue"] / b["pieces"].where(b["pieces"] > 0)
    pr0, pr1 = pr0.fillna(pr1).fillna(0.0), pr1.fillna(pr0).fillna(0.0)
    return a, b, pr0, pr1


def rpp_shapley(df: pd.DataFrame, by: list[str], p0: tuple, p1: tuple) -> pd.DataFrame:
    """Per-cell RPP contributions (rate + mix). `attrs` carries rpp0, rpp1, total."""
    a, b, pr0, pr1 = _aligned(df, by, p0, p1)
    V0, V1 = a["pieces"].sum(), b["pieces"].sum()
    s0, s1 = a["pieces"] / V0, b["pieces"] / V1
    rpp0, rpp1 = a["revenue"].sum() / V0, b["revenue"].sum() / V1
    pavg = (rpp0 + rpp1) / 2
    out = pd.DataFrame(
        {
            "pieces0": a["pieces"], "pieces1": b["pieces"],
            "share0": s0, "share1": s1, "rpp0": pr0, "rpp1": pr1,
            "rate": (pr1 - pr0) * (s0 + s1) / 2,
            "mix": (s1 - s0) * ((pr0 + pr1) / 2 - pavg),
        }
    )
    out["contribution"] = out["rate"] + out["mix"]
    total = rpp1 - rpp0
    out["explained_share"] = out["contribution"] / total if total != 0 else np.nan
    out.attrs.update(rpp0=rpp0, rpp1=rpp1, total=total)
    return out.sort_values("contribution", key=abs, ascending=False)


def aggregate_by(t: pd.DataFrame, level: str) -> pd.DataFrame:
    """Roll a finest-grain rpp_shapley table up to ONE dimension (sum of cell rate/mix).

    Use this instead of calling rpp_shapley on a single dimension when you show several
    dimensions side by side: it keeps 'rate' = pure within-cell price for every view, so all
    views sum to the same totals. (Computing rate/mix on a coarse dimension silently moves
    cross-segment mix into 'rate'.)
    """
    g = t.groupby(level=level)
    out = pd.DataFrame(
        {
            "pieces0": g["pieces0"].sum(), "pieces1": g["pieces1"].sum(),
            "share0": g["share0"].sum(), "share1": g["share1"].sum(),
            "rate": g["rate"].sum(), "mix": g["mix"].sum(),
        }
    )
    w0 = (t["pieces0"] * t["rpp0"]).groupby(level=level).sum()
    w1 = (t["pieces1"] * t["rpp1"]).groupby(level=level).sum()
    out["rpp0"] = (w0 / out["pieces0"].where(out["pieces0"] > 0)).fillna(0.0)
    out["rpp1"] = (w1 / out["pieces1"].where(out["pieces1"] > 0)).fillna(0.0)
    out["contribution"] = out["rate"] + out["mix"]
    total = t.attrs["total"]
    out["explained_share"] = out["contribution"] / total if total != 0 else np.nan
    out.attrs.update(t.attrs)
    return out.sort_values("contribution", key=abs, ascending=False)


def revenue_shapley(df: pd.DataFrame, by: list[str], p0: tuple, p1: tuple) -> pd.DataFrame:
    """Per-cell revenue change split into volume and rate effects (order-independent)."""
    a, b, pr0, pr1 = _aligned(df, by, p0, p1)
    out = pd.DataFrame(
        {
            "pieces0": a["pieces"], "pieces1": b["pieces"], "rpp0": pr0, "rpp1": pr1,
            "volume_effect": (b["pieces"] - a["pieces"]) * (pr0 + pr1) / 2,
            "rate_effect": (pr1 - pr0) * (a["pieces"] + b["pieces"]) / 2,
        }
    )
    out["delta"] = out["volume_effect"] + out["rate_effect"]
    out.attrs.update(rev0=a["revenue"].sum(), rev1=b["revenue"].sum())
    return out.sort_values("delta", key=abs, ascending=False)


def _js(p, q) -> float:
    p, q = np.asarray(p, float), np.asarray(q, float)
    m = 0.5 * (p + q)

    def kl(x, y):
        k = x > 0
        return float((x[k] * np.log(x[k] / y[k])).sum())

    return 0.5 * kl(p, m) + 0.5 * kl(q, m)


def rank_drivers(df, dims: list[str], p0: tuple, p1: tuple, top_k=3, coverage=0.67) -> list[dict]:
    """For each dimension: top elements explaining the RPP change + how much the mix moved.

    Elements are taken by |contribution| until `coverage` of the total absolute movement is
    reached (succinctness) or `top_k` elements. Dimensions are returned most 'surprising' first.
    Every dimension is aggregated from the SAME finest-grain cells, so rate/mix totals match across dimensions.
    """
    full = rpp_shapley(df, list(dims), p0, p1)  # finest grain: rate = pure within-cell price
    results = []
    for d in dims:
        t = aggregate_by(full, d)
        absum = t["contribution"].abs().sum()
        picked, run = [], 0.0
        for name, r in t.iterrows():
            picked.append(
                {
                    "element": name if not isinstance(name, tuple) else "/".join(map(str, name)),
                    "contribution": float(r["contribution"]), "rate": float(r["rate"]), "mix": float(r["mix"]),
                    "explained_share": float(r["explained_share"]),
                    "rpp0": float(r["rpp0"]), "rpp1": float(r["rpp1"]),
                    "share0": float(r["share0"]), "share1": float(r["share1"]),
                }
            )
            run += abs(r["contribution"]) / absum if absum else 0
            if len(picked) >= top_k or run >= coverage:
                break
        results.append(
            {
                "dimension": d, "total_rpp_change": float(t.attrs["total"]),
                "surprise": _js(t["share0"].values, t["share1"].values),
                "coverage": float(run), "elements": picked,
            }
        )
    return sorted(results, key=lambda r: r["surprise"], reverse=True)
