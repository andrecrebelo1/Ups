"""Customer-level analysis: movers in ABSOLUTE pieces/day, service-level switching, revenue bridge, watchlist.

Input cube columns: month (month start), customer, service_level (1|2|3), pieces, revenue.
A "period" is (first_month, last_month), both inclusive month starts, e.g. ("2025-11-01", "2026-10-01").

customer_bridge splits each customer's revenue change between two periods into THREE exact parts
(valued at the earlier period's prices, so the parts add up exactly to the total):

    volume_effect  = (V1_c - V0_c) * P0_c          customer ships more/less, at its old average price
    switch_effect  = V1_c * (sum_l u1_cl p0_cl - sum_l u0_cl p0_cl)
                                                   same customer volume, but its service-level mix moved
                                                   (u = share of the customer's pieces in level l, p0 = old price)
    rate_effect    = sum_l V1_cl * (p1_cl - p0_cl) price change within a customer x level
    volume + switch + rate == Rev1 - Rev0         (tested)

Attribution is accounting, not causality. Customers or levels missing in one period reuse the other period's price/mix
so they land in volume_effect, not in switch/rate.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

LEVELS = (1, 2, 3)
CUR = "JPY "  # RPP is yen/yuan per the profile; unconfirmed
MIN_BASE_PPD = 0.5  # ignore near-zero bases in the percent trap (else "+3,284,200%" from 0.004 pieces/day)


def month_start(x) -> pd.Timestamp:
    return pd.Timestamp(x).to_period("M").to_timestamp()


def operating_days(months) -> np.ndarray:
    """Mon-Fri days in each month (a simple proxy; replace with UPS's operating calendar)."""
    m = pd.DatetimeIndex(months)
    return np.busday_count(m.values.astype("datetime64[D]"), (m + pd.offsets.MonthBegin(1)).values.astype("datetime64[D]"))


def days_in_period(period) -> int:
    ms = pd.date_range(month_start(period[0]), month_start(period[1]), freq="MS")
    return int(operating_days(ms).sum())


def n_months(period) -> int:
    return len(pd.date_range(month_start(period[0]), month_start(period[1]), freq="MS"))


def _cells(cube, p0, p1):
    def agg(p):
        m = (cube["month"] >= month_start(p[0])) & (cube["month"] <= month_start(p[1]))
        return cube.loc[m].groupby(["customer", "service_level"])[["pieces", "revenue"]].sum()

    a, b = agg(p0), agg(p1)
    idx = a.index.union(b.index)
    return a.reindex(idx).fillna(0.0), b.reindex(idx).fillna(0.0)


def customer_bridge(cube: pd.DataFrame, p0: tuple, p1: tuple) -> pd.DataFrame:
    a, b = _cells(cube, p0, p1)
    p0r = a["revenue"] / a["pieces"].where(a["pieces"] > 0)
    p1r = b["revenue"] / b["pieces"].where(b["pieces"] > 0)
    pr0, pr1 = p0r.fillna(p1r).fillna(0.0), p1r.fillna(p0r).fillna(0.0)
    s0 = a["pieces"].groupby(level=0).transform("sum")
    s1 = b["pieces"].groupby(level=0).transform("sum")
    u0 = (a["pieces"] / s0.where(s0 > 0))
    u1 = (b["pieces"] / s1.where(s1 > 0))
    u0f = u0.fillna(u1).fillna(0.0)       # customer absent in period 0 -> use period-1 mix (no switch effect)
    u1f = u1.fillna(u0f).fillna(0.0)      # customer absent in period 1 -> use period-0 mix
    g = lambda x: x.groupby(level=0).sum()  # noqa: E731
    V0, V1 = g(a["pieces"]), g(b["pieces"])
    R0, R1 = g(a["revenue"]), g(b["revenue"])
    d0, d1 = days_in_period(p0), days_in_period(p1)
    lv = pd.Series(a.index.get_level_values(1).astype(float), index=a.index)
    sh = lambda u, k: u[u.index.get_level_values(1) == k].droplevel(1)  # noqa: E731
    out = pd.DataFrame({
        "pieces0": V0, "pieces1": V1, "ppd0": V0 / d0, "ppd1": V1 / d1,
        "rev0": R0, "rev1": R1,
        "volume_effect": (V1 - V0) * g(u0f * pr0),
        "switch_effect": V1 * g((u1f - u0f) * pr0),
        "rate_effect": g(b["pieces"] * (pr1 - pr0)),
        "avg_level0": g(u0f * lv), "avg_level1": g(u1f * lv),
        "moved_ppd": (V1 * 0.5 * g((u1f - u0f).abs()) / d1).where((V0 > 0) & (V1 > 0), 0.0),
    })
    for k in LEVELS:
        out[f"l{k}_share0"] = sh(u0f, k).reindex(out.index).fillna(0.0)
        out[f"l{k}_share1"] = sh(u1f, k).reindex(out.index).fillna(0.0)
    out["d_ppd"] = out["ppd1"] - out["ppd0"]
    out["pct"] = (out["d_ppd"] / out["ppd0"].where(out["ppd0"] > 0)) * 100
    out["d_rev"] = out["rev1"] - out["rev0"]
    out["rpp0"] = out["rev0"] / out["pieces0"].where(out["pieces0"] > 0)
    out["rpp1"] = out["rev1"] / out["pieces1"].where(out["pieces1"] > 0)
    out["level_shift"] = out["avg_level1"] - out["avg_level0"]  # > 0 means moving to a lower priority
    m = n_months(p1)
    out["switch_effect_month"] = out["switch_effect"] / m
    out.attrs.update(days0=d0, days1=d1, months=m)
    return out


def movers(br: pd.DataFrame, top_n=8) -> dict:
    """Rank by ABSOLUTE pieces/day. `pct_trap` = biggest percentages that barely move the total."""
    tot = br["d_ppd"].abs().sum()
    d = br.assign(share_of_change=br["d_ppd"].abs() / tot if tot else 0.0)
    by_pct = d[d["ppd0"] >= MIN_BASE_PPD].assign(abs_pct=lambda x: x["pct"].abs()).sort_values("abs_pct", ascending=False).head(top_n)
    return {
        "growers": d.sort_values("d_ppd", ascending=False).head(top_n),
        "decliners": d.sort_values("d_ppd").head(top_n),
        "by_pct": by_pct,
        "pct_trap": by_pct[by_pct["share_of_change"] < 0.01],
        "total_abs_change_ppd": float(tot), "net_change_ppd": float(br["d_ppd"].sum()),
        "net_change_pct": float(br["ppd1"].sum() / br["ppd0"].sum() * 100 - 100),
    }


def switchers(br: pd.DataFrame, min_shift=0.15, top_n=8) -> pd.DataFrame:
    """Customers whose volume-weighted service level moved by at least `min_shift` levels, biggest revenue effect first."""
    s = br[(br["pieces0"] > 0) & (br["pieces1"] > 0) & (br["level_shift"].abs() >= min_shift)].copy()
    s["direction"] = np.where(s["level_shift"] > 0, "downgrade", "upgrade")
    return s.reindex(s["switch_effect"].abs().sort_values(ascending=False).index).head(top_n)


def watchlist(br: pd.DataFrame, miss: pd.DataFrame | None = None, top_n=8) -> list[dict]:
    """Customers to keep an eye on: big movers (pieces/day), costly service switches, forecast misses.

    `miss` (optional) = DataFrame indexed by customer with columns actual_ppd, fc_ppd (latest month).
    score = largest of the customer's share of (a) total volume movement, (b) total switching revenue effect, (c) total forecast miss.
    """
    vol_tot = br["d_ppd"].abs().sum() or 1.0
    sw_tot = br["switch_effect_month"].abs().sum() or 1.0
    miss_tot = (miss["actual_ppd"] - miss["fc_ppd"]).abs().sum() if miss is not None and len(miss) else 1.0
    items = []
    for c, r in br.iterrows():
        tags, reasons, shares = [], [], []
        vs = abs(r["d_ppd"]) / vol_tot
        if vs >= 0.04:
            tags.append("Volume mover")
            pct = "" if pd.isna(r["pct"]) else f" ({r['pct']:+.0f}%)"
            reasons.append(f"{r['d_ppd']:+,.0f} pieces a day{pct}, {vs * 100:.0f}% of all movement")
            shares.append(vs)
        ss = abs(r["switch_effect_month"]) / sw_tot
        if abs(r["level_shift"]) >= 0.15 and ss >= 0.05 and r["pieces0"] > 0 and r["pieces1"] > 0:
            tags.append("Service switch")
            way = "toward lower priority" if r["level_shift"] > 0 else "toward higher priority"
            reasons.append(f"about {r['moved_ppd']:,.0f} pieces a day moved {way}; revenue effect {'+' if r['switch_effect_month'] >= 0 else '-'}{CUR}{abs(r['switch_effect_month']) / 1e3:,.0f}k a month")
            shares.append(ss)
        if miss is not None and c in miss.index:
            gap = miss.loc[c, "actual_ppd"] - miss.loc[c, "fc_ppd"]
            ms = abs(gap) / miss_tot
            if ms >= 0.06:
                tags.append("Forecast miss")
                reasons.append(f"latest month {gap:+,.0f} pieces a day vs forecast")
                shares.append(ms)
        if tags:
            items.append({"customer": c, "score": max(shares), "tags": tags, "reasons": reasons,
                          "d_ppd": float(r["d_ppd"]), "switch_effect_month": float(r["switch_effect_month"])})
    return sorted(items, key=lambda i: i["score"], reverse=True)[:top_n]
