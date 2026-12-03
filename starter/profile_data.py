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

ROLES = {
    "date": r"date|month|period|day|datum|maand|dt\b",
    "customer": r"customer|client|account|acct|shipper|klant|debtor|company|bill",
    "level": r"service|level|priority|product|tier|class|svc|sl\b",
    "pieces": r"piece|pcs|package|parcel|pkg|volume|qty|quantity|count|units|stuks|colli|shipments",
    "revenue": r"revenue|rev\b|amount|charge|price|sales|turnover|omzet|eur|usd|income|billing",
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
            info = f"min {s.min():,.2f}  max {s.max():,.2f}"
        elif not info:
            short = s.dropna().astype(str).str.len().max() <= 8 if nun else False
            show = nun <= 30 and (role == "level" or short) and role != "customer"
            info = "values: " + ", ".join(map(str, sorted(s.dropna().unique(), key=str)[:12])) if show else "<masked text>"
        rows.append({"column": c, "type": str(s.dtype), "empty%": round(s.isna().mean() * 100, 1), "distinct": nun, "role guess": role, "info": info})
    out = pd.DataFrame(rows)
    pd.set_option("display.width", 220, "display.max_colwidth", 90)
    print(out.to_string(index=False))
    return out, flags


def suggest(path: Path, out: pd.DataFrame, flags: dict, sep, encoding):
    pick = lambda role: next((r["column"] for _, r in out.iterrows() if r["role guess"] == role), "<COLUMN>")  # noqa: E731
    extra = (f' --sep "{sep}"' if sep != "," else "") + (f" --encoding {encoding}" if encoding != "utf-8" else "")
    extra += ' --decimal "," --thousands "."' if flags["euro"] else ""
    extra += " --dayfirst" if flags["dayfirst"] else ""
    print("\nNext step (CHECK the column names, then run):")
    print(f'  python starter/to_cube.py "{path}" --date "{pick("date")}" --customer "{pick("customer")}" --level "{pick("level")}" '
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
