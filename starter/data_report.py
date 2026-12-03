"""Aggregate report of a raw file, as TEXT you can paste to the team or to Claude. Shows NO customer names and no raw rows.

    python starter/data_report.py data\\data.csv --year Year --month Month --customer "Account Name" \\
        --level "Billing Serv Commitment Typ Desc" --pieces "Package Quantity" --revenue "RPP ¥" --adv ADV

Prints: months and rows, pieces and revenue per month, customers per month, concentration (top 1/10/100/1000 share),
volume and revenue per service code, service x month, revenue-vs-quantity check, ADV = quantity / how many days.
Needs the same --sep / --encoding / --date flags as to_cube.py when your file uses them.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from to_cube import _frames, _num  # noqa: E402


def report(path, customer, level, pieces, revenue, date=None, year=None, month=None, adv=None, sep=",", encoding="utf-8",
           decimal=".", thousands=None, dayfirst=False, chunksize=500_000, log=print):
    cols = ([date] if date else [year, month]) + [customer, level, pieces, revenue] + ([adv] if adv else [])
    acc, cust_tot, cust_by_month, sample, advr = [], {}, {}, [], []
    rows = bad_date = 0
    for df in _frames(Path(path), cols, sep, encoding, chunksize):
        rows += len(df)
        if date:
            d = pd.to_datetime(df[date], errors="coerce", dayfirst=dayfirst)
        else:
            d = pd.to_datetime(pd.DataFrame({"year": pd.to_numeric(df[year], errors="coerce"), "month": pd.to_numeric(df[month], errors="coerce"),
                                             "day": 1}), errors="coerce")
        bad_date += int(d.isna().sum())
        q, r = _num(df[pieces], decimal, thousands), _num(df[revenue], decimal, thousands)
        m = d.dt.to_period("M").astype(str)
        g = pd.DataFrame({"month": m, "svc": df[level].astype(str).str.strip(), "cust": df[customer].astype(str), "q": q, "r": r})
        g["neg"] = (g.q < 0).astype(int)
        acc.append(g.groupby(["month", "svc"]).agg(rows=("q", "size"), q=("q", "sum"), r=("r", "sum"), neg=("neg", "sum")).reset_index())
        for c, v in g.groupby("cust")["q"].sum().items():
            cust_tot[c] = cust_tot.get(c, 0.0) + v
        for mm, s in g.groupby("month")["cust"].unique().items():
            cust_by_month.setdefault(mm, set()).update(s)
        ok = (g.q > 0) & g.r.notna()
        if len(sample) < 400_000:
            sample.append(g.loc[ok, ["svc", "q", "r"]].sample(min(50_000, int(ok.sum())), random_state=0))
        if adv:
            a = _num(df[adv], decimal, thousands)
            ok2 = (a > 0) & (q > 0)
            advr.append(pd.DataFrame({"month": m[ok2], "days": q[ok2] / a[ok2]}))
    t = pd.concat(acc).groupby(["month", "svc"], as_index=False).sum()
    log(f"\nRows read: {rows:,}. Unreadable dates: {bad_date:,}.")
    bm = t.groupby("month").agg(rows=("rows", "sum"), pieces=("q", "sum"), revenue=("r", "sum"), neg_rows=("neg", "sum"))
    bm["customers"] = [len(cust_by_month.get(mm, ())) for mm in bm.index]
    bm["rev/piece"] = bm.revenue / bm.pieces
    pd.set_option("display.width", 200)
    log("\n== By month ==")
    log(bm.round(2).to_string())
    tot = pd.Series(cust_tot).sort_values(ascending=False)
    pos = tot.clip(lower=0)
    log(f"\n== Customers == {len(tot):,} distinct. Share of all pieces held by the top 1 / 10 / 100 / 1000: " +
        " / ".join(f"{pos.iloc[:n].sum() / pos.sum() * 100:.1f}%" for n in (1, 10, 100, 1000)))
    bs = t.groupby("svc").agg(rows=("rows", "sum"), pieces=("q", "sum"), revenue=("r", "sum"))
    bs["share%"] = bs.pieces / bs.pieces.sum() * 100
    bs["rev/piece"] = bs.revenue / bs.pieces
    log("\n== By service code (sorted by volume) ==")
    log(bs.sort_values("pieces", ascending=False).round(2).to_string())
    t["year"] = t["month"].str[:4]
    pv = t.pivot_table(index="svc", columns="year", values="q", aggfunc="sum").fillna(0)
    pv = pv.loc[bs.sort_values("pieces", ascending=False).index]
    shr = (pv / pv.sum() * 100).round(1)
    log("\n== Share of each year's pieces by service code (%), and pieces (thousands) ==")
    log(pd.concat({"share%": shr, "pieces_k": (pv / 1000).round(0).astype(int)}, axis=1).to_string())
    last = t["month"].max()
    jo = t[t["month"].str[5:7] <= last[5:7]].pivot_table(index="svc", columns="year", values="q", aggfunc="sum").fillna(0)
    jo = jo.loc[bs.sort_values("pieces", ascending=False).index]
    log(f"\n== Same months only (Jan to {last[5:7]}) in each year, pieces (thousands), so years compare fairly ==")
    log((jo / 1000).round(0).astype(int).to_string())
    s = pd.concat(sample)
    if len(s) > 50:
        rho = float(s.q.rank().corr(s.r.rank()))
        b = pd.qcut(s.q, 5, duplicates="drop")
        ratio = (s.r / s.q).groupby(b, observed=True).median()
        medr = s.r.groupby(b, observed=True).median()
        log(f"\n== Revenue column vs quantity (sample of {len(s):,} rows with quantity > 0) == rank correlation {rho:.2f}")
        for iv in ratio.index:
            log(f"   quantity {iv.left:>10,.0f} .. {iv.right:>10,.0f}: median revenue/quantity {ratio[iv]:>10.2f}   median revenue {medr[iv]:>12,.2f}")
        byrate = (s.r / s.q).groupby(s.svc).median().sort_values(ascending=False)
        log("   median revenue/quantity by service code: " + ", ".join(f"{k} {v:.2f}" for k, v in byrate.items()))
    if advr:
        a = pd.concat(advr)
        dm = a.groupby("month")["days"].median().round(2)
        log("\n== ADV check: median (quantity / ADV) per month, i.e. the number of days ADV divides by ==")
        log("   " + ", ".join(f"{k}: {v}" for k, v in dm.items()))
    return bm, bs


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", type=Path)
    for a in ("customer", "level", "pieces", "revenue"):
        ap.add_argument(f"--{a}", required=True)
    for a in ("date", "year", "month", "adv"):
        ap.add_argument(f"--{a}", default=None)
    ap.add_argument("--sep", default=",")
    ap.add_argument("--encoding", default="utf-8")
    ap.add_argument("--decimal", default=".")
    ap.add_argument("--thousands", default=None)
    ap.add_argument("--dayfirst", action="store_true")
    a = ap.parse_args()
    if not a.path.exists():
        sys.exit(f"File not found: {a.path}")
    report(a.path, a.customer, a.level, a.pieces, a.revenue, a.date, a.year, a.month, a.adv, a.sep, a.encoding, a.decimal, a.thousands, a.dayfirst)
