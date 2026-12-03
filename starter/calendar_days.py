"""Working-day calendar: the per-month day count ("divisor") behind the ADV column.

In the raw UPS file, ADV = Package Quantity / D, where D is a per-month day count
that is the same for ~82-98% of the rows (and ~98.7% of the pieces) of a month.
That D is NOT the number of weekdays in the calendar month. It fits this rule
(34 of 34 observed months, 2024-01 .. 2026-10):

    D(month) = 5 x (number of Wednesdays in the month)
               - (public holidays falling on Mon-Fri of those weeks)

i.e. every Monday-Friday week belongs to the month that contains its WEDNESDAY
(so a week that straddles two months is counted wholly in one of them), and each
public holiday is deducted from the week it falls in, whichever calendar month
that day is in (e.g. 1 Jan 2026, a Thursday, is deducted from December 2025).

Holiday set (Netherlands-style). Status in the data (2024-01..2026-10):
  VERIFIED (removing it breaks at least one observed month):
    New Year (1 Jan), Easter Monday, King's Day (27 Apr; verified only by
    2026, when it was a Monday), Ascension Day, Whit Monday, 24/25/26 Dec,
    Liberation Day (5 May) in 2025.
  VERIFIED NOT A HOLIDAY: Good Friday, 1 May, 3 Oct, 31 Dec, and Liberation
    Day in 2026 (a Tuesday).
  ASSUMED (not testable in the data): Liberation Day is a day off only in
    lustrum years (year % 5 == 0: 2025, 2030, ...). 2024 fell on a Sunday, so
    "every year" vs "lustrum only" is separated only by 2026. Also the
    weekday identity of a holiday is not testable: a month count cannot tell
    Ascension Thursday from the Friday after it (same week, same month).
  King's Day on a Sunday moves to Saturday 26 Apr, which never costs a
  weekday, so the shift is irrelevant here.

Only numpy/pandas/stdlib are used.

CLI:
    python starter/calendar_days.py data/data.csv [--out data/clean/calendar.csv]
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

import pandas as pd

LAST_RULE_MONTH = (2027, 12)


def easter(year: int) -> dt.date:
    """Gregorian Easter Sunday (anonymous / Meeus-Jones-Butcher algorithm)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return dt.date(year, month, day + 1)


def holidays(year: int) -> dict[dt.date, str]:
    """Public holidays of `year` (any weekday, weekends included) -> name."""
    e = easter(year)
    td = dt.timedelta
    h = {
        dt.date(year, 1, 1): "New Year",
        e + td(days=1): "Easter Monday",
        dt.date(year, 4, 27): "King's Day",
        e + td(days=39): "Ascension Day",
        e + td(days=50): "Whit Monday",
        dt.date(year, 12, 24): "Christmas Eve",
        dt.date(year, 12, 25): "Christmas Day",
        dt.date(year, 12, 26): "Boxing Day",
    }
    if year % 5 == 0:  # lustrum years only (assumed; verified for 2025, absent 2026)
        h[dt.date(year, 5, 5)] = "Liberation Day"
    return dict(sorted(h.items()))


def _is_holiday(d: dt.date) -> bool:
    return d in holidays(d.year)


def working_days(year: int, month: int) -> int:
    """Rule-based day count: Mon-Fri of weeks whose Wednesday is in the month, less holidays."""
    d = dt.date(year, month, 1)
    n = 0
    while d.month == month:
        if d.weekday() == 2:  # Wednesday -> the whole Mon-Fri week belongs to this month
            monday = d - dt.timedelta(days=2)
            for k in range(5):
                if not _is_holiday(monday + dt.timedelta(days=k)):
                    n += 1
        d += dt.timedelta(days=1)
    return n


def observed_days(raw_csv_path) -> pd.DataFrame:
    """Modal divisor round(Package Quantity / ADV) per month from the raw file.

    Rows with ADV > 0 and quantity > 0 only. Returns columns: month ('YYYY-MM'),
    days_observed, share_rows (% of rows at the mode), share_pieces (% of pieces).
    Only numeric columns are read; account names are never loaded.
    """
    df = pd.read_csv(raw_csv_path, usecols=["Year", "Month", "Package Quantity", "ADV"])
    df = df[(df["ADV"] > 0) & (df["Package Quantity"] > 0)].copy()
    df["div"] = (df["Package Quantity"] / df["ADV"]).round().astype(int)
    out = []
    for (y, m), g in df.groupby(["Year", "Month"]):
        mode = int(g["div"].value_counts().idxmax())
        sel = g["div"] == mode
        out.append(
            {
                "month": f"{int(y):04d}-{int(m):02d}",
                "days_observed": mode,
                "share_rows": round(100 * sel.mean(), 1),
                "share_pieces": round(100 * g.loc[sel, "Package Quantity"].sum() / g["Package Quantity"].sum(), 1),
            }
        )
    return pd.DataFrame(out)


def build_calendar(raw_csv_path) -> pd.DataFrame:
    """Observed months from the file, then rule months through 2027-12."""
    obs = observed_days(raw_csv_path).set_index("month")
    first = obs.index.min()
    y, m = int(first[:4]), int(first[5:])
    rows = []
    while (y, m) <= LAST_RULE_MONTH:
        key = f"{y:04d}-{m:02d}"
        rule = working_days(y, m)
        if key in obs.index:
            o = int(obs.loc[key, "days_observed"])
            rows.append((key, o, rule, "observed", o == rule))
        else:
            rows.append((key, pd.NA, rule, "rule", pd.NA))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    cal = pd.DataFrame(rows, columns=["month", "days_observed", "days_rule", "source", "rule_matches_observed"])
    cal["days_observed"] = cal["days_observed"].astype("Int64")
    return cal


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("raw_csv", help="raw data file, e.g. data/data.csv")
    p.add_argument("--out", default=None, help="write calendar CSV here, e.g. data/clean/calendar.csv")
    a = p.parse_args(argv)
    cal = build_calendar(a.raw_csv)
    n_obs = int((cal["source"] == "observed").sum())
    n_ok = int((cal["rule_matches_observed"] == True).sum())  # noqa: E712
    print(f"observed months: {n_obs}; rule matches observed in {n_ok}/{n_obs}")
    bad = cal[cal["rule_matches_observed"] == False]  # noqa: E712
    for _, r in bad.iterrows():
        print(f"  MISMATCH {r['month']}: observed {r['days_observed']} vs rule {r['days_rule']}")
    if a.out:
        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        cal.to_csv(out, index=False)
        print(f"wrote {out} ({len(cal)} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
