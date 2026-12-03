"""Deterministic price-volume-mix (PVM) and RPP bridges.

Rule: ALL numbers come from this code. The LLM only narrates (see explain.py).

Revenue bridge between base period 0 and comparison period 1, over dimension i
(segment, service, or segment x service):

    Rev  = sum_i V_i * p_i             (V = pieces, p = RPP of cell i)
    Volume = (V1 - V0) * Pbar0          Pbar0 = Rev0 / V0   (overall base RPP)
    Mix    = sum_i (V1_i - V1 * s0_i) * p0_i               s0_i = V0_i / V0
    Rate   = sum_i V1_i * (p1_i - p0_i)                    ("price" / yield within cell)
    Volume + Mix + Rate == Rev1 - Rev0                     (exact; tested)

RPP bridge (what moved *revenue per piece*, independent of volume):

    RPP1 - RPP0 = Rate_rpp + Mix_rpp
    Rate_rpp = sum_i s1_i * (p1_i - p0_i)
    Mix_rpp  = sum_i (s1_i - s0_i) * p0_i

Cells that did not exist in period 0 get p0_i = Pbar0 (so they land in Rate, not Mix);
documented simplification - mention it if asked.
"""
from __future__ import annotations

import pandas as pd


def _cells(df: pd.DataFrame, by: list[str], start, end) -> pd.DataFrame:
    m = (df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))
    g = df.loc[m].groupby(by, as_index=True)[["pieces", "revenue"]].sum()
    g["rpp"] = g["revenue"] / g["pieces"]
    return g


def pvm_bridge(df: pd.DataFrame, by: list[str], p0: tuple, p1: tuple) -> dict:
    a, b = _cells(df, by, *p0), _cells(df, by, *p1)
    idx = a.index.union(b.index)
    a, b = a.reindex(idx).fillna({"pieces": 0.0, "revenue": 0.0}), b.reindex(idx).fillna({"pieces": 0.0, "revenue": 0.0})
    V0, V1, R0, R1 = a["pieces"].sum(), b["pieces"].sum(), a["revenue"].sum(), b["revenue"].sum()
    Pbar0, Pbar1 = R0 / V0, R1 / V1
    p0c = (a["revenue"] / a["pieces"]).where(a["pieces"] > 0, Pbar0)
    p1c = (b["revenue"] / b["pieces"]).where(b["pieces"] > 0, p0c)
    s0, s1 = a["pieces"] / V0, b["pieces"] / V1

    volume = (V1 - V0) * Pbar0
    mix_cell = (b["pieces"] - V1 * s0) * p0c
    rate_cell = b["pieces"] * (p1c - p0c)
    rpp_rate_cell = s1 * (p1c - p0c)
    rpp_mix_cell = (s1 - s0) * p0c

    detail = pd.DataFrame(
        {
            "pieces0": a["pieces"], "pieces1": b["pieces"],
            "pieces_chg_pct": (b["pieces"] / a["pieces"].where(a["pieces"] > 0) - 1) * 100,
            "rpp0": p0c, "rpp1": p1c,
            "rpp_chg_pct": (p1c / p0c - 1) * 100,
            "mix_effect_$": mix_cell, "rate_effect_$": rate_cell,
            "rpp_rate_$": rpp_rate_cell, "rpp_mix_$": rpp_mix_cell,
        }
    )
    return {
        "dims": by,
        "revenue_bridge": {
            "rev0": R0, "rev1": R1, "delta": R1 - R0,
            "volume": volume, "mix": float(mix_cell.sum()), "rate": float(rate_cell.sum()),
        },
        "rpp_bridge": {
            "rpp0": Pbar0, "rpp1": Pbar1, "delta": Pbar1 - Pbar0,
            "rate": float(rpp_rate_cell.sum()), "mix": float(rpp_mix_cell.sum()),
        },
        "volume": {"v0": V0, "v1": V1, "chg_pct": (V1 / V0 - 1) * 100},
        "detail": detail.sort_values("rate_effect_$", key=abs, ascending=False),
    }
