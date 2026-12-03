"""Convert a big Excel file to CSV without opening Excel (streams row by row, low memory). Run on your own laptop.

    python starter/xlsx_to_csv.py "C:\\path\\to\\file.xlsx"                 # writes data/data.csv from ALL data sheets (2024, 2025, 2026 ...)
    python starter/xlsx_to_csv.py file.xlsx --sheet "Sheet2" --out data/x.csv

Needs:  pip install openpyxl.   Prints the sheet names and the row count. Excel sheets stop at 1,048,576 rows: if the file is that
long, the data may have been cut off when it was made.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def convert(path: Path, out: Path, sheet=None, log=print) -> int:
    """Default: ALL sheets with the same header as the first one, stacked into one CSV (year-per-sheet workbooks).
    Sheets whose name starts with '_' (Excel recovery or helper sheets) are skipped. --sheet X reads only that sheet."""
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    log(f"Sheets in the file: {wb.sheetnames}")
    names = [sheet] if sheet else [n for n in wb.sheetnames if not n.startswith("_")]
    out.parent.mkdir(parents=True, exist_ok=True)
    n, header = 0, None
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for name in names:
            ws = wb[name]
            rows = ws.iter_rows(values_only=True)
            first = next(rows, None)
            if first is None:
                log(f"Sheet '{name}' is empty, skipped.")
                continue
            h = ["" if v is None else str(v).strip() for v in first]
            perm = None
            if header is None:
                header = h
                w.writerow(h)
                n += 1
            elif h != header:
                norm = lambda xs: [x.casefold() for x in xs]  # noqa: E731
                if sorted(norm(h)) == sorted(norm(header)):
                    pos = {x: i for i, x in enumerate(norm(h))}
                    perm = [pos[x] for x in norm(header)]
                    log(f"Sheet '{name}': same columns in a different order, reordered by name.")
                elif len(h) == len(header) and sum(a != b for a, b in zip(norm(h), norm(header))) <= 2:
                    diff = [(a, b) for a, b in zip(header, h) if a.casefold() != b.casefold()]
                    log(f"Sheet '{name}': column name(s) differ, matched by POSITION (check this is right): {diff}")
                else:
                    log(f"Sheet '{name}' SKIPPED, its header differs from the first sheet.")
                    log(f"   first sheet ({len(header)} cols): {header}")
                    log(f"   this sheet  ({len(h)} cols): {h}")
                    continue
            k = 0
            for row in rows:
                vals = ["" if v is None else v for v in row]
                w.writerow([vals[i] if i < len(vals) else "" for i in perm] if perm else vals)
                k += 1
                n += 1
                if n % 100_000 == 0:
                    log(f"  {n:,} rows ...")
            log(f"Sheet '{name}': {k:,} data rows")
            if k + 1 >= 1_048_000:
                log(f"WARNING: sheet '{name}' has about 1,048,576 rows = Excel's maximum. It may be cut off.")
    wb.close()
    log(f"\nWrote {out}  ({n:,} rows including the header)")
    return n


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", type=Path)
    ap.add_argument("--sheet", default=None)
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "data.csv")
    a = ap.parse_args()
    if not a.path.exists():
        sys.exit(f"File not found: {a.path}")
    convert(a.path, a.out, a.sheet)
    print(f"Next:  python starter/profile_data.py {a.out} --nrows 2000000")
