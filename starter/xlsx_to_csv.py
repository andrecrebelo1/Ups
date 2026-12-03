"""Convert a big Excel file to CSV without opening Excel (streams row by row, low memory). Run on your own laptop.

    python starter/xlsx_to_csv.py "C:\\path\\to\\file.xlsx"                 # writes data/data.csv from the first sheet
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
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    log(f"Sheets in the file: {wb.sheetnames}")
    ws = wb[sheet] if sheet else wb[wb.sheetnames[0]]
    log(f"Reading sheet '{ws.title}' ... (several minutes for 80 MB; a counter shows progress)")
    out.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for row in ws.iter_rows(values_only=True):
            w.writerow(["" if v is None else v for v in row])
            n += 1
            if n % 100_000 == 0:
                log(f"  {n:,} rows ...")
    wb.close()
    log(f"\nWrote {out}  ({n:,} rows including the header)")
    if n >= 1_048_000:
        log("WARNING: about 1,048,576 rows = Excel's maximum. The data may be cut off. Check that the last months are complete.")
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
