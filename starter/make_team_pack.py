"""Make the TEAM DATA PACK (goes in git, folder `team-data/`) from the leader's full clean files (`data/clean/`, not in git).

    python starter/make_team_pack.py [--clean-dir data/clean] [--out team-data] [--holdout-months 3]

Why a cut: the 3 teams are scored on a BLIND hold-out (docs/11). The pack holds history up to the cutoff only; the last
`--holdout-months` months stay with the leader, so no team can see the answers. Calendar rows are kept for ALL months (day counts are not a secret).
Also writes data/train_cube.csv and data/holdout_secret.csv for the leader's scoring (git-ignored; never into the pack).

The pack NEVER contains customer_map.csv (the key from C-ids to real account names).
Data is pseudonymised REAL UPS data; UPS confirmed it may be used and shared with the team. The repo must stay PRIVATE.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CUT_FILES = ["cube.csv", "cube_codes.csv", "totals_monthly.csv"]
FORBIDDEN = {"customer_map.csv", "holdout_secret.csv"}


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def make_pack(clean_dir, out_dir, holdout_months=3, leader_dir=None) -> dict:
    clean, out = Path(clean_dir), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cube = pd.read_csv(clean / "cube.csv", parse_dates=["month"])
    last = cube["month"].max()
    cut = last - pd.DateOffset(months=holdout_months - 1)  # first hidden month
    files = {}
    for name in CUT_FILES:
        df = pd.read_csv(clean / name, parse_dates=["month"])
        df[df["month"] < cut].assign(month=lambda d: d["month"].dt.strftime("%Y-%m-%d")).to_csv(out / name, index=False)
        files[name] = {"rows": int((df["month"] < cut).sum())}
    cal = pd.read_csv(clean / "calendar.csv")
    cal.to_csv(out / "calendar.csv", index=False)
    files["calendar.csv"] = {"rows": len(cal)}
    (out / "cleaning_report.txt").write_text((clean / "cleaning_report.txt").read_text(encoding="utf-8"), encoding="utf-8")
    for n in files:
        files[n]["sha256"] = _sha(out / n)
    info = {"history_through": (cut - pd.DateOffset(months=1)).strftime("%Y-%m"), "hidden_months": holdout_months,
            "full_data_through": last.strftime("%Y-%m"), "files": files}
    (out / "PACK.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    assert not (FORBIDDEN & {p.name for p in out.iterdir()}), "forbidden file in pack"
    # leader-only files for the official blind scoring (data/ is git-ignored)
    ldir = Path(leader_dir) if leader_dir else ROOT / "data"
    ldir.mkdir(parents=True, exist_ok=True)
    cube[cube["month"] < cut].to_csv(ldir / "train_cube.csv", index=False)
    cube[cube["month"] >= cut].to_csv(ldir / "holdout_secret.csv", index=False)
    return info


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clean-dir", default=str(ROOT / "data" / "clean"))
    ap.add_argument("--out", default=str(ROOT / "team-data"))
    ap.add_argument("--holdout-months", type=int, default=3)
    a = ap.parse_args()
    info = make_pack(a.clean_dir, a.out, a.holdout_months)
    print(f"Team pack in {a.out}: history through {info['history_through']}, {info['hidden_months']} months hidden (full data through {info['full_data_through']}).")
    for n, f in info["files"].items():
        print(f"  {n:22s} {f['rows']:>8,} rows")


if __name__ == "__main__":
    main()
