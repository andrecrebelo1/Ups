"""Turn a raw customer/shipment file into the cube the engine needs. Run it on your own laptop; the output stays local.

    python starter/to_cube.py raw.csv --date "Ship Date" --customer "Account" --level "Service" --pieces "Packages" --revenue "Revenue"

Output (default data/cube.csv, git-ignored): month (YYYY-MM-01), customer, service_level (1|2|3), pieces, revenue
Customers are ANONYMISED by default (C-001 = largest). The private key goes to data/customer_map.csv (also git-ignored).

Options: --sep ";"  --encoding latin-1  --decimal ","  --thousands "."  --dayfirst  --level-map "A=1,B=2,C=3"
         --no-anonymize  --drop-last-month  --out path.csv   (reads in chunks, so 100 MB+ files are fine)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent


def _num(s: pd.Series, decimal=".", thousands=None) -> pd.Series:
    s = s.astype(str).str.strip()
    if thousands:
        s = s.str.replace(thousands, "", regex=False)
    if decimal != ".":
        s = s.str.replace(decimal, ".", regex=False)
    return pd.to_numeric(s, errors="coerce")


def _levels(s: pd.Series, level_map: dict | None) -> pd.Series:
    s = s.astype(str).str.strip()
    if level_map:
        return s.map(level_map).astype("float")
    return pd.to_numeric(s.str.extract(r"(\d)")[0], errors="coerce")


def _frames(path: Path, cols: list[str], sep, encoding, chunksize):
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xls"):
        print("Excel file: reading can take a while. Exporting it to CSV first is faster.")
        yield pd.read_excel(path, usecols=cols, dtype=str)
    elif suffix == ".parquet":
        yield pd.read_parquet(path, columns=cols).astype(str)
    else:
        yield from pd.read_csv(path, sep=sep, encoding=encoding, usecols=cols, dtype=str, chunksize=chunksize, low_memory=False)


def build_cube(path, date=None, customer=None, level=None, pieces=None, revenue=None, sep=",", encoding="utf-8", decimal=".", thousands=None,
               dayfirst=False, level_map=None, anonymize=True, drop_last_month=False, chunksize=500_000, log=print,
               year=None, month=None, top=None, revenue_is_rate=False):
    """date OR (year AND month) gives the month. top=N keeps the N largest customers and groups the rest as OTHER.
    revenue_is_rate=True means the revenue column is a rate per piece, so revenue = rate x pieces."""
    path = Path(path)
    if not date and not (year and month):
        raise SystemExit("Give --date, or --year and --month.")
    date_cols = [date] if date else [year, month]
    cols = date_cols + [customer, level, pieces, revenue]
    parts, stats = [], {"rows": 0, "bad_date": 0, "bad_level": 0, "bad_num": 0}
    bad_levels: dict[str, int] = {}
    for df in _frames(path, cols, sep, encoding, chunksize):
        stats["rows"] += len(df)
        if date:
            d = pd.to_datetime(df[date], errors="coerce", dayfirst=dayfirst)
        else:
            d = pd.to_datetime(pd.DataFrame({"year": pd.to_numeric(df[year], errors="coerce"), "month": pd.to_numeric(df[month], errors="coerce"),
                                             "day": 1}), errors="coerce")
        lv = _levels(df[level], level_map)
        pc, rv = _num(df[pieces], decimal, thousands), _num(df[revenue], decimal, thousands)
        if revenue_is_rate:
            rv = rv * pc
        bad_date, bad_level, bad_num = d.isna(), ~lv.isin([1, 2, 3]), pc.isna() | rv.isna()
        stats["bad_date"] += int(bad_date.sum()); stats["bad_level"] += int(bad_level.sum()); stats["bad_num"] += int(bad_num.sum())
        for v, n in df.loc[bad_level & ~bad_date, level].astype(str).value_counts().head(8).items():
            bad_levels[v] = bad_levels.get(v, 0) + int(n)
        ok = ~(bad_date | bad_level | bad_num)
        g = (pd.DataFrame({"month": d[ok].dt.to_period("M").dt.to_timestamp(), "customer": df.loc[ok, customer].astype(str).str.strip(),
                           "service_level": lv[ok].astype(int), "pieces": pc[ok], "revenue": rv[ok]})
             .groupby(["month", "customer", "service_level"], as_index=False)[["pieces", "revenue"]].sum())
        parts.append(g)
    if not parts:
        raise SystemExit("No rows were read. Check --sep and --encoding.")
    if stats["rows"] >= 1_040_000 and path.suffix.lower() in (".xlsx", ".xls"):
        log("  WARNING: this Excel file has about 1,048,576 rows, which is Excel's maximum. Rows beyond that limit may have been cut off when the "
            "file was made: check that the last months are complete.")
    cube = pd.concat(parts).groupby(["month", "customer", "service_level"], as_index=False)[["pieces", "revenue"]].sum()
    log(f"\nRead {stats['rows']:,} rows. Dropped: {stats['bad_date']:,} with an unreadable date, {stats['bad_level']:,} with a service level "
        f"that is not 1/2/3, {stats['bad_num']:,} with unreadable numbers.")
    if stats["bad_level"] and bad_levels:
        log(f"  Service-level values that were dropped (most common): {bad_levels}. Use --level-map \"VALUE=1,VALUE=2,VALUE=3\" to map them.")
    if stats["bad_date"] > 0.05 * stats["rows"]:
        log("  WARNING: more than 5% of dates were unreadable. Try --dayfirst, or check the date column.")
    neg = int((cube["pieces"] <= 0).sum())
    if neg:
        log(f"  Removed {neg:,} customer-months with zero or negative pieces (returns/credits).")
        cube = cube[cube["pieces"] > 0]

    months = pd.date_range(cube["month"].min(), cube["month"].max(), freq="MS")
    tot = cube.groupby("month")["pieces"].sum().reindex(months).fillna(0)
    gaps = [m.strftime("%Y-%m") for m in tot.index[tot == 0]]
    if gaps:
        log(f"  WARNING: months with NO volume at all: {gaps}. The forecast would treat every customer as lost in those months. "
            f"Fix the file or restrict the dates.")
    if len(tot) >= 4 and tot.iloc[-1] < 0.7 * tot.iloc[-4:-1].median():
        log(f"  WARNING: the last month ({months[-1]:%Y-%m}) has only {tot.iloc[-1] / tot.iloc[-4:-1].median() * 100:.0f}% of a normal month. "
            f"It may be incomplete. Re-run with --drop-last-month to exclude it.")
    if drop_last_month:
        cube = cube[cube["month"] < cube["month"].max()]
        log(f"  Dropped the last month. Data now ends {cube['month'].max():%Y-%m}.")

    n_customers = cube["customer"].nunique()
    if top and n_customers > top:
        big = cube.groupby("customer")["pieces"].sum().nlargest(top)
        share = big.sum() / cube["pieces"].sum() * 100
        cube["customer"] = cube["customer"].where(cube["customer"].isin(big.index), "OTHER")
        cube = cube.groupby(["month", "customer", "service_level"], as_index=False)[["pieces", "revenue"]].sum()
        log(f"  Kept the {top:,} largest of {n_customers:,} customers ({share:.0f}% of all pieces). The other {n_customers - top:,} are grouped as OTHER.")

    mapping = None
    if anonymize:
        order = cube.loc[cube["customer"] != "OTHER"].groupby("customer")["pieces"].sum().sort_values(ascending=False).index
        w = max(3, len(str(len(order))))
        mapping = pd.DataFrame({"customer": order, "anon": [f"C-{i + 1:0{w}d}" for i in range(len(order))]})
        cube = cube.merge(mapping, on="customer", how="left")
        cube["customer"] = cube["anon"].fillna("OTHER")
        cube = cube.drop(columns="anon")
    cube = cube[["month", "customer", "service_level", "pieces", "revenue"]].sort_values(["month", "customer", "service_level"]).reset_index(drop=True)
    return cube, mapping


def summary(cube: pd.DataFrame, log=print):
    lv = cube.groupby("service_level")["pieces"].sum()
    log(f"\nCube: {len(cube):,} rows, {cube['customer'].nunique():,} customers, {cube['month'].min():%Y-%m} to {cube['month'].max():%Y-%m} "
        f"({cube['month'].nunique()} months). Pieces by service level: " + ", ".join(f"L{k} {v / lv.sum() * 100:.0f}%" for k, v in lv.items()))
    log(f"Revenue per piece overall: {cube['revenue'].sum() / cube['pieces'].sum():.2f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", type=Path)
    for a in ("customer", "level", "pieces", "revenue"):
        ap.add_argument(f"--{a}", required=True, help=f"name of the {a} column")
    ap.add_argument("--date", default=None, help="name of the date column (or use --year and --month)")
    ap.add_argument("--year", default=None, help="name of a year column")
    ap.add_argument("--month", default=None, help="name of a month (1-12) column")
    ap.add_argument("--top", type=int, default=None, help="keep the N largest customers, group the rest as OTHER (recommended with 1,000s of customers)")
    ap.add_argument("--revenue-is-rate", action="store_true", help="revenue column is a rate per piece: revenue = rate x pieces")
    ap.add_argument("--sep", default=",")
    ap.add_argument("--encoding", default="utf-8")
    ap.add_argument("--decimal", default=".")
    ap.add_argument("--thousands", default=None)
    ap.add_argument("--dayfirst", action="store_true")
    ap.add_argument("--level-map", default=None, help='e.g. "A=1,B=2,C=3"')
    ap.add_argument("--no-anonymize", action="store_true")
    ap.add_argument("--drop-last-month", action="store_true")
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "cube.csv")
    a = ap.parse_args()
    if not a.path.exists():
        sys.exit(f"File not found: {a.path}")
    lmap = dict(kv.split("=", 1) for kv in a.level_map.split(",")) if a.level_map else None
    lmap = {k.strip(): int(v) for k, v in lmap.items()} if lmap else None
    cube, mapping = build_cube(a.path, a.date, a.customer, a.level, a.pieces, a.revenue, a.sep, a.encoding, a.decimal, a.thousands, a.dayfirst,
                               lmap, not a.no_anonymize, a.drop_last_month, year=a.year, month=a.month, top=a.top,
                               revenue_is_rate=a.revenue_is_rate)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    cube.to_csv(a.out, index=False)
    summary(cube)
    print(f"\nWrote {a.out}  (local only, git-ignored)")
    if mapping is not None:
        mp = a.out.parent / "customer_map.csv"
        mapping.to_csv(mp, index=False)
        print(f"Private key (real name -> C-001...): {mp}  (never share or commit it)")
    print(f"Next:  python starter/run_all.py {a.out}")
