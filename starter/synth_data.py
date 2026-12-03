"""SYNTHETIC shipment data shaped like a parcel carrier's world.

NOT UPS DATA. Use only until the real/sample data is available (ask UPS: question 1).
The stories baked in are the ones a good solution should *rediscover automatically*:

  1. Enterprise "large_account" volume glides down over 2 years (Amazon-style glide-down).
  2. SMB grows steadily (revenue-quality mix shift upward).
  3. Peak season (Nov-Dec) bump + weekday seasonality (no Sunday volume).
  4. A fuel-surcharge shock + general rate increase lifts RPP in one segment.
  5. Ground Saver (cheap) share rises in a late window -> negative mix effect on RPP.

Columns: date, segment, service, pieces, revenue
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SEGMENTS = ["large_account", "smb", "healthcare", "b2c_other"]
SERVICES = ["ground", "air", "ground_saver"]


def make_synthetic(start="2023-01-01", end="2026-06-30", seed=7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    days = pd.date_range(start, end, freq="D")
    t = np.arange(len(days))
    doy = days.dayofyear.values
    dow = days.dayofweek.values

    weekday = np.array([1.00, 1.03, 1.02, 1.01, 1.05, 0.45, 0.05])[dow]
    peak = 1 + 0.30 * np.exp(-((doy - 335) / 22.0) ** 2)  # late-Nov / Dec bump
    yearly = 1 + 0.04 * np.sin(2 * np.pi * (doy - 80) / 365.25)

    base = {"large_account": 7_000_000, "smb": 2_300_000, "healthcare": 600_000, "b2c_other": 3_000_000}
    trend = {
        "large_account": -0.00055,  # steady glide-down
        "smb": +0.00018,
        "healthcare": +0.00030,
        "b2c_other": 0.0,
    }
    base_rpp = {"large_account": 7.6, "smb": 12.8, "healthcare": 14.5, "b2c_other": 9.4}
    svc_share0 = {"ground": 0.70, "air": 0.10, "ground_saver": 0.20}
    svc_rpp_mult = {"ground": 1.00, "air": 3.10, "ground_saver": 0.62}

    gri =(pd.Series(days).dt.year.values - 2023) * 0.055 + 1  # annual rate increase compounding
    fuel = np.ones(len(days))
    fuel[(days >= "2025-03-01") & (days <= "2025-09-30")] = 1.045  # fuel surcharge shock
    # service shares per (segment, day); ground_saver gains share late in the window
    out = []
    for seg in SEGMENTS:
        shares = {}
        for svc in SERVICES:
            share = svc_share0[svc] * np.ones(len(days))
            if svc == "ground_saver" and seg in ("large_account", "b2c_other"):
                share = np.clip(share + np.clip((t - 1050) / 1050, 0, 1) * 0.12, 0, 0.6)
            shares[svc] = share
        tot = sum(shares.values())
        vol_seg = base[seg] / 5.5 * weekday * peak * yearly * np.exp(trend[seg] * t)
        for svc in SERVICES:
            pieces = vol_seg * shares[svc] / tot * rng.normal(1.0, 0.025, len(days))
            rpp = base_rpp[seg] * svc_rpp_mult[svc] * gri * fuel * rng.normal(1.0, 0.004, len(days))
            if seg == "smb":
                rpp = rpp * (1 + 0.03 * (days >= "2025-01-01"))  # SMB-specific surcharge uplift
            out.append(
                pd.DataFrame(
                    {
                        "date": days,
                        "segment": seg,
                        "service": svc,
                        "pieces": np.maximum(pieces, 0).round(),
                        "revenue": (np.maximum(pieces, 0).round() * rpp).round(2),
                    }
                )
            )
    return pd.concat(out, ignore_index=True)


if __name__ == "__main__":
    df = make_synthetic()
    print(df.head())
    print(df.groupby("segment")[["pieces", "revenue"]].sum())
