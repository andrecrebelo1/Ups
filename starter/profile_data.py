"""Look inside a raw data file WITHOUT exposing customer names. Run it on your own laptop.

    python starter/profile_data.py path/to/file.csv [--sep ";"] [--encoding latin-1] [--nrows 200000]

Prints, per column: type, % empty, number of distinct values, a guess of its role (date / customer / service level /
pieces / revenue) and a short description. Text values are MASKED unless the column is a service level or holds only
short codes, so customer names never appear. It also detects dd/mm/yyyy dates and European numbers (1.234,56) and
prints the command for the next step with the right flags.
Safe to share the output with teammates; still do not paste raw rows.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

# Order matters: the first role whose pattern matches wins.
ROLES = {
    "year": r"^year$|^jaar$|^yr$",
    "date": r"date|month|period|datum|maand|^day$",
    "customer": r"customer|client|account|acct|shipper|klant|debtor|company",
    "level": r"serv|commit|level|priority|tier|svc|\bsl\b",
    "pieces": r"piece|pcs|quantity|qty|count|units|stuks|colli|shipments|parcel|volume",
    "revenue": r"revenue|\brev\b|amount|charge|price|sales|turnover|omzet|income|billing|rpp|eur|usd|jpy|cny|[¥€$£]",
}
EURO_NUM = re.compile(r"^-?\d{1,3}(\.\d{3})*,\d+$|^-?\d+,\d+$")


def guess_role(name: str) -> str:
    n = name.lower()
    for role, rx in ROLES.items():
        if re.search(rx, n):
            return role
    return ""


def read_sample(path: Path, sep, encoding, nrows):
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xls"):
        print("Excel file: this can be slow. Saving it as CSV from Excel is faster. Reading the first sheet...")
        return pd.read_excel(path, nrows=nrows)
    if suffix == ".parquet":
        return pd.read_parquet(path).head(nrows)
    return pd.read_csv(path, sep=sep, encoding=encoding, nrows=nrows, low_memory=False)


def date_parse(s: pd.Series):
    """Best parse of a text column as dates: returns (parsed, dayfirst, share_parsed)."""
    sample = s.dropna().astype(str)
    sample = sample.sample(min(3000, len(sample)), random_state=0)  # random rows: a date-sorted head only has days 1-12
    best = (None, False, 0.0)
    for dayfirst in (False, True):
        p = pd.to_datetime(sample, errors="coerce", dayfirst=dayfirst)
        if p.notna().mean() > best[2]:
            best = (p, dayfirst, float(p.notna().mean()))
    return best


def profile(path: Path, sep=",", encoding="utf-8", nrows=200_000):
    size_mb = path.stat().st_size / 1e6
    df = read_sample(path, sep, encoding, nrows)
    print(f"\nFile: {path.name}  ({size_mb:.0f} MB)  columns: {df.shape[1]}  sampled rows: {len(df):,}")
    rows, flags = [], {"dayfirst": False, "euro": False}
    for c in df.columns:
        s, role = df[c], guess_role(str(c))
        nun = s.nunique(dropna=True)
        info = ""
        is_text = not pd.api.types.is_numeric_dtype(s)
        if is_text and nun:
            parsed, dayfirst, share = date_parse(s)
            if share > 0.8:
                role = role or "date"
                flags["dayfirst"] = flags["dayfirst"] or (role == "date" and dayfirst)
                info = f"dates {parsed.min():%Y-%m-%d} .. {parsed.max():%Y-%m-%d} (in sample){'; looks like dd/mm/yyyy' if dayfirst else ''}"
            elif role in ("pieces", "revenue"):
                txt = s.dropna().astype(str).str.strip().head(2000)
                if txt.map(lambda v: bool(EURO_NUM.match(v))).mean() > 0.5:
                    flags["euro"] = True
                    info = "numbers stored as text with decimal comma (European format)"
        if not info and pd.api.types.is_numeric_dtype(s):
            info = (f"values: {[x.item() if hasattr(x, 'item') else x for x in sorted(s.dropna().unique())[:12]]}" if 0 < nun <= 12 else f"min {s.min():,.2f}  max {s.max():,.2f}")
        elif not info:
            show = 0 < nun <= 30 and role != "customer"
            info = "values: " + ", ".join(map(str, sorted(s.dropna().unique(), key=str)[:30])) if show else "<masked text>"
        rows.append({"column": c, "type": str(s.dtype), "empty%": round(s.isna().mean() * 100, 1), "distinct": nun, "role guess": role, "info": info})
    out = pd.DataFrame(rows)
    pd.set_option("display.width", 220, "display.max_colwidth", 90)
    print(out.to_string(index=False))
    extras(df, out, flags)
    return out, flags



def _to_num(s: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(s):
        return s.astype(float)
    t = s.astype(str).str.strip()
    if t.head(2000).map(lambda v: bool(EURO_NUM.match(v))).mean() > 0.5:
        t = t.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    return pd.to_numeric(t, errors="coerce")


def extras(df: pd.DataFrame, out: pd.DataFrame, flags: dict):
    """Checks that decide how the file must be read. Shows no customer names."""
    col = lambda role: next((r["column"] for _, r in out.iterrows() if r["role guess"] == role), None)  # noqa: E731
    yc, dc, lc, pc, rc, cc = col("year"), col("date"), col("level"), col("pieces"), col("revenue"), col("customer")
    print("\n--- Checks ---")
    if yc and dc and pd.api.types.is_numeric_dtype(df[dc]) and df[dc].dropna().between(1, 12).all():
        flags["year_month"] = (yc, dc)
        ym = df.groupby([yc, dc]).size()
        print(f"Dates are split into a Year column ('{yc}') and a Month column ('{dc}') -> the data is MONTHLY.")
        print(f"Months in this sample: {', '.join(f'{int(a)}-{int(b):02d}' for a, b in ym.index)}  (rows per month: {int(ym.min()):,} to {int(ym.max()):,})")
        print("  The sample is only the FIRST rows of the file. If the file is sorted by date it covers the early months only.")
    if cc:
        print(f"Customers in this sample: {df[cc].nunique():,}. A cube with this many customers is huge: use to_cube --top N (the long tail is grouped as OTHER).")
    if pc:
        q = _to_num(df[pc])
        print(f"Quantity column '{pc}': {int((q < 0).sum()):,} rows are negative (credits/returns), {int((q == 0).sum()):,} are zero.")
    if lc:
        vc = df.groupby(lc)[pc].sum() if pc else df[lc].value_counts()
        vc = _to_num(vc) if pc else vc
        vc = vc.sort_values(ascending=False)
        print(f"\nService column '{lc}': {len(vc)} distinct values (these are NOT 1/2/3, they need a mapping). Share of {'quantity' if pc else 'rows'} in the sample:")
        for v, n in vc.items():
            print(f"   {n / vc.sum() * 100:5.1f}%  {v}")
    if pc and rc:
        q, r = _to_num(df[pc]), _to_num(df[rc])
        ok = (q > 0) & r.notna()
        if ok.sum() > 10:
            corr = float(q[ok].corr(r[ok]))
            rho = float(q[ok].rank().corr(r[ok].rank()))  # rank correlation without scipy
            ratio = float((r[ok] / q[ok]).median())
            print(f"\nRevenue column '{rc}' vs quantity '{pc}' (rows with quantity > 0): Pearson {corr:.2f}, rank (Spearman) {rho:.2f}, median revenue/quantity {ratio:.2f}.")
            b = pd.qcut(q[ok], 5, duplicates="drop")
            tab = (r[ok] / q[ok]).groupby(b, observed=True).median()
            med_r = r[ok].groupby(b, observed=True).median()
            print("  By quantity size (small to large):  revenue/quantity  |  median revenue")
            for iv in tab.index:
                print(f"    quantity {iv.left:>10,.0f} .. {iv.right:>10,.0f}:  {tab[iv]:>10.2f}  |  {med_r[iv]:>12,.2f}")
            if rho > 0.5 and tab.max() / max(tab.min(), 1e-9) < 3:
                print("  -> revenue grows with quantity and revenue/quantity is steady: looks like TOTAL revenue for the row.")
            elif tab.iloc[0] > 3 * tab.iloc[-1]:
                print("  -> revenue/quantity falls as quantity grows: looks like a RATE per piece (or a per-row price), not a total.")
            else:
                print("  -> unclear. Do NOT trust revenue numbers until UPS confirms what this column is.")
            print("  Confirm with UPS. If it is a rate, revenue = rate x quantity (use --revenue-is-rate).")

def suggest(path: Path, out: pd.DataFrame, flags: dict, sep, encoding):
    pick = lambda role: next((r["column"] for _, r in out.iterrows() if r["role guess"] == role), "<COLUMN>")  # noqa: E731
    extra = (f' --sep "{sep}"' if sep != "," else "") + (f" --encoding {encoding}" if encoding != "utf-8" else "")
    extra += ' --decimal "," --thousands "."' if flags["euro"] else ""
    extra += " --dayfirst" if flags["dayfirst"] else ""
    if int(out.loc[out["role guess"] == "customer", "distinct"].max() or 0) > 2000:
        extra += " --top 1000"
    print("\nNext step (CHECK the column names, then run):")
    ym = flags.get("year_month")
    datearg = f'--year "{ym[0]}" --month "{ym[1]}"' if ym else f'--date "{pick("date")}"'
    print(f'  python starter/to_cube.py "{path}" {datearg} --customer "{pick("customer")}" --level "{pick("level")}" '
          f'--pieces "{pick("pieces")}" --revenue "{pick("revenue")}"{extra}')
    print('Add --level-map "A=1,B=2,C=3" if the service levels are not 1/2/3.')


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", type=Path)
    ap.add_argument("--sep", default=",")
    ap.add_argument("--encoding", default="utf-8")
    ap.add_argument("--nrows", type=int, default=200_000)
    a = ap.parse_args()
    if not a.path.exists():
        sys.exit(f"File not found: {a.path}")
    res, fl = profile(a.path, a.sep, a.encoding, a.nrows)
    suggest(a.path, res, fl, a.sep, a.encoding)
