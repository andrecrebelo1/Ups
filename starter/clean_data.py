"""Clean the raw UPS file ONCE into the shared files every sub-team uses. Run on any laptop that has the raw file (numpy + pandas only).

    python starter/clean_data.py data/data.csv                 # writes data/clean/*  (git-ignored)
    python starter/clean_data.py data/data.csv --level-map "SL01=1,SL02=3,..."   # when UPS gives the real mapping

The raw file is the CSV made by starter/xlsx_to_csv.py. The result is deterministic: the same raw file and the same options give
byte-identical outputs, so teammates can rebuild instead of passing files around (the manifest lists checksums to compare).

Outputs (data/clean/, all git-ignored, anonymised, customer IDs C-0001 = largest):
  cube.csv           month, customer, service_level (1|2|3), pieces, revenue      <- the contract file (copy to data/cube.csv)
  cube_codes.csv     month, customer, service_code (SL01..SL21), pieces, revenue   <- same customers, raw service codes (re-map when UPS answers).
                     It keeps credits, so it differs from cube.csv by exactly the R5 amount (see cleaning_report.txt)
  totals_monthly.csv month, pieces, revenue, accounts, pieces_new_format, revenue_new_format, mixed_format
                                                                                  <- ALL accounts (not only the kept ones): use it for total-level forecasts.
                     Dec 2025 mixes old- and new-format rows; its old-rows-only base is pieces - pieces_new_format
  customer_map.csv   customer, account name key                                    <- PRIVATE: never share or commit
  cleaning_report.txt, manifest.json                                              <- every rule, its effect, checksums

Rules (each one is logged with its effect; see docs/11-clean-data.md):
  R1 drop a partial last month        R2 cap one-off quantity spikes (vs the LOCAL median of +-6 months)
  R3 zero the revenue of billing-reversal rows (rate < -5000 and revenue < -1,000,000); all other rates are kept as given
  R4 sum duplicate (account, code, month) keys
  R5 keep credits (netted). In cube.csv a negative level cell is moved into the same customer's other levels (customer-month total kept);
     a customer-month whose total is zero or negative is removed from cube.csv only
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
SPIKE_FACTOR = 10         # ... and above this many times the LOCAL median of the account's other months (+-SPIKE_WINDOW months)
SPIKE_WINDOW = 6          # months on each side
SPIKE_MIN_NEIGHBOURS = 3  # fewer neighbouring months than this: cannot tell, so no cap
RATE_REVERSAL = -5_000    # a row is a billing REVERSAL (it cancels an earlier spike) if its rate is below this ...
REVERSAL_REVENUE = -1_000_000  # ... AND its revenue is below this. Its revenue is set to 0. All other rates are kept as given.


def load_raw(path, cols=COLS, sep=",", encoding="utf-8") -> pd.DataFrame:
    use = list(cols.values())
    df = pd.read_csv(path, sep=sep, encoding=encoding, usecols=lambda c: c in set(use) | {"Distance"}, low_memory=False)
    out = df[use].copy()
    out.columns = list(cols)
    out["distance"] = pd.to_numeric(df["Distance"], errors="coerce") if "Distance" in df else np.nan
    return out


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
    # new-format marker: in the raw file the 'Distance' column is the constant 0.1 in old-format rows and holds total revenue in new-format rows
    df["newfmt"] = df["distance"].notna() & (df["distance"] != 0.1)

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

    # R2 spikes: one row far above the LOCAL level of the same account (median of its other months within +-SPIKE_WINDOW months)
    acct_month = df.groupby(["account", "month"])["q"].sum()
    cand = df.index[df["q"] > SPIKE_MIN]
    spike_rows, cap_to = [], []
    if len(cand):
        accts = set(df.loc[cand, "account"])
        sub = acct_month[acct_month.index.get_level_values(0).isin(accts)]
        series = {a: x.droplevel(0) for a, x in sub.groupby(level=0)}
        for i in cand:
            a_, m_, q_ = df.at[i, "account"], df.at[i, "month"], df.at[i, "q"]
            x = series[a_]
            nb = x[(x.index >= m_ - pd.DateOffset(months=SPIKE_WINDOW)) & (x.index <= m_ + pd.DateOffset(months=SPIKE_WINDOW)) & (x.index != m_) & (x > 0)]
            if len(nb) >= SPIKE_MIN_NEIGHBOURS and q_ > SPIKE_FACTOR * nb.median():
                spike_rows.append(i)
                cap_to.append(float(nb.median()))
    removed = float(sum(df.at[i, "q"] - c for i, c in zip(spike_rows, cap_to)))
    for i, c in zip(spike_rows, cap_to):
        df.at[i, "q"] = c
    fx["spikes"] = {"rows": len(spike_rows), "pieces_removed": removed, "candidates_checked": int(len(cand))}
    log(f"R2  capped {len(spike_rows)} quantity spike row(s) (of {len(cand)} rows above {SPIKE_MIN:,}) to the local median of the account: {removed:,.0f} pieces removed")

    # R3 revenue = rate x quantity as given. Only reversal rows (rate < RATE_REVERSAL) get revenue 0: they cancel a spike that R2 already capped.
    df["rev"] = df["rate"] * df["q"]
    rev_before = float(df["rev"].sum())
    reversal = (df["rate"] < RATE_REVERSAL) & (df["rev"] < REVERSAL_REVENUE)
    fx["reversal_rows"] = {"rows": int(reversal.sum()), "revenue_removed": float(df.loc[reversal, "rev"].sum())}
    df.loc[reversal, "rev"] = 0.0
    fx["rate_rows_kept_as_given"] = {"rate_zero": int((df["rate"] == 0).sum()), "rate_negative_not_reversal": int(((df["rate"] < 0) & ~reversal).sum()),
                                     "rate_above_5000": int((df["rate"] > 5000).sum())}
    log(f"R3  zeroed the revenue of {int(reversal.sum())} reversal row(s) (rate below {RATE_REVERSAL:,} and revenue below {REVERSAL_REVENUE:,}) ({fx['reversal_rows']['revenue_removed']:,.0f}); "
        f"kept as given: {fx['rate_rows_kept_as_given']['rate_zero']:,} zero rates, {fx['rate_rows_kept_as_given']['rate_negative_not_reversal']:,} other negative rates, "
        f"{fx['rate_rows_kept_as_given']['rate_above_5000']:,} rates above 5,000")

    fx["rows_out"] = int(len(df))
    fx["pieces_out"] = float(df["q"].sum())
    fx["revenue_out"] = float(df["rev"].sum())
    return df[["month", "account", "code", "q", "rev", "newfmt"]], fx


def build(rows: pd.DataFrame, level_map=None, top=1000, recent_top=500, log=print) -> dict:
    level_map = level_map or PROXY_LEVEL_MAP
    # R4 sum duplicate keys
    n0 = len(rows)
    rows = rows.assign(qn=np.where(rows["newfmt"], rows["q"], 0.0), rn=np.where(rows["newfmt"], rows["rev"], 0.0)) if "newfmt" in rows else rows.assign(qn=0.0, rn=0.0)
    g = rows.groupby(["month", "account", "code"], as_index=False)[["q", "rev"]].sum()
    log(f"R4  summed {n0 - len(g):,} duplicate (account, code, month) rows")
    months = pd.date_range(g["month"].min(), g["month"].max(), freq="MS")
    tot = rows.groupby("month").agg(pieces=("q", "sum"), revenue=("rev", "sum"), accounts=("account", "nunique"),
                                    pieces_new_format=("qn", "sum"), revenue_new_format=("rn", "sum")).reindex(months)
    tot["mixed_format"] = (tot["pieces_new_format"] > 0) & (tot["pieces_new_format"] < tot["pieces"] * 0.999)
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
    # R5 credits: a negative (or zero) level cell is moved into the same customer's other levels, pro rata to their pieces, so each
    # customer-month total is kept. A customer-month whose total is zero or negative is removed from cube.csv (cube_codes/totals keep it).
    cube = cube.reset_index(drop=True)
    npos = cube["pieces"] <= 0
    cube["_pp"] = np.where(npos, 0.0, cube["pieces"])
    cube["_np"] = np.where(npos, cube["pieces"], 0.0)
    cube["_nr"] = np.where(npos, cube["revenue"], 0.0)
    gb = cube.groupby(["month", "customer"])
    pos_sum, np_sum, nr_sum = gb["_pp"].transform("sum"), gb["_np"].transform("sum"), gb["_nr"].transform("sum")
    valid = (pos_sum > 0) & (pos_sum + np_sum > 0)
    realloc = valid & ~npos
    share = np.where(realloc, cube["pieces"] / pos_sum.where(pos_sum > 0, 1.0), 0.0)
    cube["pieces"] = np.where(realloc, cube["pieces"] + np_sum * share, cube["pieces"])
    cube["revenue"] = np.where(realloc, cube["revenue"] + nr_sum * share, cube["revenue"])
    dropped = ~valid
    fl = {"negative_cells": int(npos.sum()), "reallocated_pieces": float(cube.loc[valid & npos, "pieces"].sum()),
          "dropped_customer_months": int(cube.loc[dropped, ["month", "customer"]].drop_duplicates().shape[0]),
          "pieces": float(cube.loc[dropped, "pieces"].sum()), "revenue": float(cube.loc[dropped, "revenue"].sum())}
    log(f"R5  credits: {fl['negative_cells']} level cells had zero or negative pieces; {fl['reallocated_pieces']:,.0f} pieces moved into the customer's other levels; "
        f"{fl['dropped_customer_months']} customer-months with a zero/negative total removed from cube.csv ({fl['pieces']:,.0f} pieces; cube.csv is that much larger than cube_codes.csv)")
    cube = cube[valid & ~npos].drop(columns=["_pp", "_np", "_nr"])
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
        for c in ("pieces", "revenue", "pieces_new_format", "revenue_new_format"):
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
    log_lines.append(f"CHECK conservation (cube + removed credit months == cleaned rows == cube_codes == totals file): {'PASS' if ok else 'FAIL'}")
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
              "partial_share": PARTIAL_SHARE, "spike_min": SPIKE_MIN, "spike_factor": SPIKE_FACTOR, "spike_window": SPIKE_WINDOW,
              "rate_reversal": RATE_REVERSAL, "reversal_revenue": REVERSAL_REVENUE}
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
