"""Clean the raw UPS file ONCE into the shared files every sub-team uses. Run on any laptop that has the raw file (numpy + pandas only).

    python starter/clean_data.py data/data.csv                 # writes data/clean/*  (git-ignored)
    python starter/clean_data.py data/data.csv --level-map "SL01=1,SL02=3,..."   # when UPS gives the real mapping

The raw file is the CSV made by starter/xlsx_to_csv.py. The result is deterministic: the same raw file and the same options give
byte-identical outputs, so teammates can rebuild instead of passing files around (the manifest lists checksums to compare).

Outputs (data/clean/, all git-ignored, anonymised, customer IDs C-0001 = largest):
  cube.csv           month, customer, service_level (1|2|3), pieces, revenue      <- the contract file (copy to data/cube.csv)
  cube_codes.csv     month, customer, service_code (SL01..SL21), pieces, revenue   <- same customers, raw service codes (re-map when UPS answers).
                     It keeps credits, so it differs from cube.csv by exactly the R5 amount (see cleaning_report.txt)
  totals_monthly.csv month, pieces, revenue, accounts                              <- ALL accounts (not only the kept ones): use it for total-level forecasts
  customer_map.csv   customer, account name key                                    <- PRIVATE: never share or commit
  cleaning_report.txt, manifest.json                                              <- every rule, its effect, checksums

Rules (each one is logged with its effect; see docs/11-clean-data.md):
  R1 drop a partial last month        R2 cap one-off quantity spikes        R3 repair impossible rates (<=0 or >5000)
  R4 sum duplicate (account, code, month) keys   R5 keep credits (netted); remove customer cells with zero/negative net pieces from cube.csv only
  R6 keep the top-N accounts (full history) plus the top-M of the last 12 months, group the rest as OTHER
  R7 map the 21 service codes to levels 1/2/3 with a PROXY map (price bands, OUR assumption until UPS answers)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

COLS = dict(year="Year", month="Month", account="Account Name", pieces="Package Quantity", rate="RPP ¥",
            code="Billing Serv Commitment Typ Desc")

# PROXY (ours, not UPS's definition): codes grouped into price bands. 1 = highest rate per piece. Confirm with UPS.
PROXY_LEVEL_MAP = {"SL01": 1, "SL02": 3, "SL03": 1, "SL04": 1, "SL05": 2, "SL06": 3, "SL07": 3, "SL08": 2, "SL09": 1, "SL10": 2,
                   "SL11": 3, "SL12": 3, "SL13": 3, "SL14": 2, "SL15": 1, "SL16": 1, "SL17": 2, "SL18": 3, "SL19": 1, "SL20": 1,
                   "SL21": 2}

PARTIAL_SHARE = 0.70      # last month with fewer rows than this share of the previous 3 months' median = partial
SPIKE_MIN = 50_000        # a row is a spike if it is above this ...
SPIKE_FACTOR = 10         # ... and above this many times the account's median monthly pieces
SPIKE_CAP_FACTOR = 3      # a spike is capped to this many times the account's median monthly pieces
RATE_MAX = 5_000          # rates above this (or <= 0) are impossible/unreliable and are repaired


def load_raw(path, cols=COLS, sep=",", encoding="utf-8") -> pd.DataFrame:
    use = list(cols.values())
    df = pd.read_csv(path, sep=sep, encoding=encoding, usecols=use, low_memory=False)[use]
    df.columns = list(cols)
    return df


def clean(raw: pd.DataFrame, log=print) -> tuple[pd.DataFrame, dict]:
    """Rows -> cleaned rows with q (pieces) and rev (revenue). Returns (rows, effects)."""
    df = raw.copy()
    fx: dict = {"rows_in": int(len(df))}
    for c in ("year", "month", "pieces", "rate"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["account"] = df["account"].astype(str).str.strip()
    df["code"] = df["code"].astype(str).str.strip()
    bad = df[["year", "month", "pieces", "rate"]].isna().any(axis=1) | ~df["month"].between(1, 12)
    fx["unreadable_rows_dropped"] = int(bad.sum())
    df = df[~bad].copy()
    df["month"] = pd.to_datetime(dict(year=df["year"].astype(int), month=df["month"].astype(int), day=1))
    df = df.drop(columns="year")
    df["q"] = df["pieces"].astype(float)

    # R1 partial last month
    per = df.groupby("month").size().sort_index()
    fx["partial_month"] = None
    if len(per) >= 4 and per.iloc[-1] < PARTIAL_SHARE * per.iloc[-4:-1].median():
        last = per.index[-1]
        m = df["month"] == last
        fx["partial_month"] = {"month": f"{last:%Y-%m}", "rows": int(m.sum()), "rows_typical": float(per.iloc[-4:-1].median()),
                               "pieces": float(df.loc[m, "q"].sum())}
        log(f"R1  dropped partial last month {last:%Y-%m}: {int(m.sum()):,} rows vs about {per.iloc[-4:-1].median():,.0f} in a normal month")
        df = df[~m].copy()

    # R2 spikes: one row far above the account's own median month
    acct_month = df.groupby(["account", "month"])["q"].sum()
    med = acct_month[acct_month > 0].groupby("account").median()
    df["acct_median"] = df["account"].map(med)
    spike = (df["q"] > SPIKE_MIN) & (df["q"] > SPIKE_FACTOR * df["acct_median"])
    fx["spikes"] = {"rows": int(spike.sum()), "pieces_removed": float((df.loc[spike, "q"] - SPIKE_CAP_FACTOR * df.loc[spike, "acct_median"]).sum())}
    df.loc[spike, "q"] = SPIKE_CAP_FACTOR * df.loc[spike, "acct_median"]
    log(f"R2  capped {int(spike.sum())} quantity spike row(s) to {SPIKE_CAP_FACTOR}x the account's median month: {fx['spikes']['pieces_removed']:,.0f} pieces removed")

    # R3 impossible rates: replaced by the quantity-weighted mean rate of the same service code in the same month
    sane = (df["rate"] > 0) & (df["rate"] <= RATE_MAX)
    ok = df[sane & (df["q"] > 0)]
    w = (ok["rate"] * ok["q"]).groupby([ok["code"], ok["month"]]).sum() / ok["q"].groupby([ok["code"], ok["month"]]).sum()
    wc = (ok["rate"] * ok["q"]).groupby(ok["code"]).sum() / ok["q"].groupby(ok["code"]).sum()
    wall = float((ok["rate"] * ok["q"]).sum() / ok["q"].sum())
    key = pd.MultiIndex.from_frame(df[["code", "month"]])
    fill = pd.Series(w.reindex(key).to_numpy(), index=df.index)
    fill = fill.fillna(df["code"].map(wc)).fillna(wall)
    rev_before = float((df["rate"] * df["q"]).sum())
    df["rate_clean"] = np.where(sane, df["rate"], fill)
    df["rev"] = df["rate_clean"] * df["q"]
    fx["bad_rate_rows"] = int((~sane).sum())
    fx["rate_repair_revenue_change"] = float(df["rev"].sum() - rev_before)
    log(f"R3  repaired {int((~sane).sum()):,} rows with a rate <= 0 or > {RATE_MAX}: revenue {fx['rate_repair_revenue_change'] / rev_before * 100:+.2f}% (pieces untouched)")

    fx["rows_out"] = int(len(df))
    fx["pieces_out"] = float(df["q"].sum())
    fx["revenue_out"] = float(df["rev"].sum())
    return df[["month", "account", "code", "q", "rev"]], fx


def build(rows: pd.DataFrame, level_map=None, top=1000, recent_top=500, log=print) -> dict:
    level_map = level_map or PROXY_LEVEL_MAP
    # R4 sum duplicate keys
    n0 = len(rows)
    g = rows.groupby(["month", "account", "code"], as_index=False)[["q", "rev"]].sum()
    log(f"R4  summed {n0 - len(g):,} duplicate (account, code, month) rows")
    months = pd.date_range(g["month"].min(), g["month"].max(), freq="MS")
    tot = g.groupby("month").agg(pieces=("q", "sum"), revenue=("rev", "sum"), accounts=("account", "nunique")).reindex(months)
    gaps = [f"{m:%Y-%m}" for m in tot.index[tot["pieces"].isna()]]
    if gaps:
        raise SystemExit(f"Months with no data at all: {gaps}. Fix the raw file first.")
    tot.index.name = "month"
    # R6 which accounts stay individual (deterministic ties: by name)
    by_acct = g.groupby("account")["q"].sum().reset_index().sort_values(["q", "account"], ascending=[False, True])
    keep = set(by_acct["account"].head(top))
    last12 = g[g["month"] > months[-13]] if len(months) > 12 else g
    rec = last12.groupby("account")["q"].sum().reset_index().sort_values(["q", "account"], ascending=[False, True])
    keep |= set(rec["account"].head(recent_top))
    order = by_acct[by_acct["account"].isin(keep)]["account"].tolist()
    width = max(4, len(str(len(order))))
    anon = {a: f"C-{i + 1:0{width}d}" for i, a in enumerate(order)}
    g["customer"] = g["account"].map(anon).fillna("OTHER")
    share_p = g.loc[g["customer"] != "OTHER", "q"].sum() / g["q"].sum() * 100
    share_r = g.loc[g["customer"] != "OTHER", "rev"].sum() / g["rev"].sum() * 100
    log(f"R6  kept {len(order):,} accounts individually ({share_p:.1f}% of pieces, {share_r:.1f}% of revenue); {g['account'].nunique() - len(order):,} grouped as OTHER")
    codes = g.groupby(["month", "customer", "code"], as_index=False)[["q", "rev"]].sum().rename(columns={"code": "service_code", "q": "pieces", "rev": "revenue"})
    # R7 codes -> levels
    unknown = sorted(set(codes["service_code"]) - set(level_map))
    if unknown:
        raise SystemExit(f"Service codes without a level: {unknown}. Add them to --level-map.")
    cube = codes.assign(service_level=codes["service_code"].map(level_map).astype(int)).groupby(["month", "customer", "service_level"], as_index=False)[["pieces", "revenue"]].sum()
    # R5 floor customer cells with zero or negative net pieces (credits larger than the month's volume; a cell with 0 pieces has no rate)
    neg = cube["pieces"] <= 0
    fl = {"cells": int(neg.sum()), "pieces": float(cube.loc[neg, "pieces"].sum()), "revenue": float(cube.loc[neg, "revenue"].sum())}
    log(f"R5  credits: {fl['cells']} customer-level cells had zero or negative net pieces ({fl['pieces']:,.0f} pieces); removed from cube.csv "
        f"(cube_codes.csv and totals_monthly.csv keep them, so cube.csv is that many pieces larger than cube_codes.csv)")
    cube = cube[~neg]
    mp = pd.DataFrame({"customer": list(anon.values()), "account": list(anon.keys())})
    return {"cube": cube.sort_values(["month", "customer", "service_level"]).reset_index(drop=True),
            "codes": codes.sort_values(["month", "customer", "service_code"]).reset_index(drop=True),
            "totals": tot.reset_index(), "map": mp, "floored": fl, "kept": len(order), "kept_pieces_pct": share_p, "kept_revenue_pct": share_r,
            "g_total_pieces": float(g["q"].sum()), "g_total_revenue": float(g["rev"].sum())}


def write(out: dict, fx: dict, out_dir: Path, log_lines: list[str], params: dict):
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {"cube.csv": out["cube"], "cube_codes.csv": out["codes"], "totals_monthly.csv": out["totals"], "customer_map.csv": out["map"]}
    for name, df in files.items():
        df2 = df.copy()
        if "month" in df2:
            df2["month"] = pd.to_datetime(df2["month"]).dt.strftime("%Y-%m-01")
        for c in ("pieces", "revenue"):
            if c in df2:
                df2[c] = df2[c].round(2)
        df2.to_csv(out_dir / name, index=False, lineterminator="\n")
    # conservation: nothing may vanish between the cleaned rows and the outputs (except the documented credit floor)
    cp, cr = float(out["cube"]["pieces"].sum()), float(out["cube"]["revenue"].sum())
    ep = out["g_total_pieces"] - out["floored"]["pieces"]
    er = out["g_total_revenue"] - out["floored"]["revenue"]
    ok = abs(cp - ep) <= 1.0 and abs(cr - er) <= max(1.0, abs(er) * 1e-9)
    cp2 = float(out["codes"]["pieces"].sum())
    ok &= abs(cp2 - out["g_total_pieces"]) <= 1.0 and abs(float(out["totals"]["pieces"].sum()) - out["g_total_pieces"]) <= 1.0
    log_lines.append(f"CHECK conservation (cube + credit floor == cleaned rows == totals file): {'PASS' if ok else 'FAIL'}")
    manifest = {"params": params, "effects": fx, "rows": {k: int(len(v)) for k, v in files.items()}, "months": [str(out["totals"]["month"].min())[:7], str(out["totals"]["month"].max())[:7]],
                "kept_accounts": out["kept"], "kept_pieces_pct": round(out["kept_pieces_pct"], 2), "kept_revenue_pct": round(out["kept_revenue_pct"], 2),
                "sha256": {n: hashlib.sha256((out_dir / n).read_bytes()).hexdigest() for n in files if n != "customer_map.csv"}}
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))
    (out_dir / "cleaning_report.txt").write_text("\n".join(log_lines) + "\n")
    if not ok:
        raise SystemExit("Conservation check FAILED, see cleaning_report.txt")
    return manifest


def run(path, out_dir, level_map=None, top=1000, recent_top=500, sep=",", encoding="utf-8", log=print):
    lines: list[str] = []

    def lg(m):
        lines.append(m)
        log(m)
    raw = load_raw(path, sep=sep, encoding=encoding)
    rows, fx = clean(raw, lg)
    out = build(rows, level_map, top, recent_top, lg)
    params = {"top": top, "recent_top": recent_top, "level_map": level_map or PROXY_LEVEL_MAP, "level_map_is_proxy": level_map is None,
              "partial_share": PARTIAL_SHARE, "spike_min": SPIKE_MIN, "spike_factor": SPIKE_FACTOR, "rate_max": RATE_MAX}
    return write(out, fx, Path(out_dir), lines, params), out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", type=Path)
    ap.add_argument("--out-dir", type=Path, default=ROOT / "data" / "clean")
    ap.add_argument("--top", type=int, default=1000)
    ap.add_argument("--recent-top", type=int, default=500)
    ap.add_argument("--level-map", default=None, help='e.g. "SL01=1,SL02=3,..." (default: our proxy price-band map)')
    ap.add_argument("--sep", default=",")
    ap.add_argument("--encoding", default="utf-8")
    a = ap.parse_args()
    if not a.path.exists():
        sys.exit(f"File not found: {a.path}")
    lm = {k.strip(): int(v) for k, v in (kv.split("=", 1) for kv in a.level_map.split(","))} if a.level_map else None
    m, _ = run(a.path, a.out_dir, lm, a.top, a.recent_top, a.sep, a.encoding)
    print(f"\nWrote {a.out_dir}  (local only, git-ignored). Months {m['months'][0]} to {m['months'][1]}; customer_map.csv is PRIVATE.")
    print(f"Next:  copy {a.out_dir / 'cube.csv'} to data/cube.csv and run  python starter/run_all.py")
