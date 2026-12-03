"""Monthly customer x service-level forecast, honest backtests, and the monthly correction loop (numpy + pandas only).

Baseline model ("YoY with shrunk growth", applied to each customer's TOTAL, then split by its recent service-level mix):
    forecast(month m) = actual(m - 12 months) x g
    g = 1 + w * (R - 1),  R = last-6-month pieces / same 6 months a year earlier
    w = V / (V + k)       V = pieces in those two windows -> small, noisy series are pulled toward g = 1
Beyond the first 12 forecast months the base is itself a forecast, so growth is damped (g ** phi).
Customers with no volume in the last 3 months stay at 0, and customers with less than 12 months of history are held flat at
their recent level (a ramp-up is not growth). New/lost customers in the future are NOT predicted ("existing customers only").

Baseline to beat = seasonal naive (same month last year). ML models should be compared on the SAME backtest.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from customer_analysis import month_start


def wide(cube: pd.DataFrame, value="pieces") -> pd.DataFrame:
    months = pd.date_range(cube["month"].min(), cube["month"].max(), freq="MS")
    w = cube.pivot_table(index="month", columns=["customer", "service_level"], values=value, aggfunc="sum")
    return w.reindex(months).fillna(0.0)


def _future(origin, horizon_end):
    return pd.date_range(month_start(origin) + pd.offsets.MonthBegin(1), month_start(horizon_end), freq="MS")


def forecast_pieces_bottomup(Y: pd.DataFrame, origin, horizon_end, k=1_000_000.0, phi=0.5, window=6) -> pd.DataFrame:
    origin = month_start(origin)
    hist = Y.loc[:origin]  # nothing after the origin is ever read (no leakage)
    future, n = _future(origin, horizon_end), len(hist)
    out = {}
    for col in Y.columns:
        y = hist[col]
        vals = y.to_dict()
        g = 1.0
        if n >= window + 12:
            last, prior = y.iloc[-window:].sum(), y.iloc[-(window + 12):-12].sum()
            if prior > 0:
                w = (last + prior) / (last + prior + k)
                g = float(np.clip(1 + w * (last / prior - 1), 0.4, 2.0))
        recent, dead = y.iloc[-3:].mean(), y.iloc[-3:].sum() == 0
        nz = np.flatnonzero(y.values > 0)
        is_new = len(nz) > 0 and nz[0] > n - 12  # only truly new (<12 months of history) are held flat   # started inside the last 18 months: still ramping up
        if is_new:
            g = 1.0                                           # do not extrapolate a ramp-up as growth
        fc = {}
        for m in future:
            if dead:
                fc[m] = 0.0
                continue
            if is_new:                                        # hold new customers flat at their recent level
                fc[m] = vals[m] = recent
                continue
            bm = m - pd.DateOffset(months=12)
            base = vals.get(bm, np.nan)
            if not base > 0:
                base = recent
            val = base * g ** (1.0 if bm <= origin else phi)
            fc[m], vals[m] = val, val
        out[col] = pd.Series(fc)
    return pd.DataFrame(out)


def forecast_pieces(Y: pd.DataFrame, origin, horizon_end, method="topdown", mix_months=3, **kw) -> pd.DataFrame:
    """Default = TOP-DOWN: forecast each customer's TOTAL, then split it by the customer's service-level mix of the last
    `mix_months` months. Why: forecasting every level separately re-extrapolates a downgrade that has already finished
    (a flat customer then shows +35%). On the simulated backtest accuracy is about the same, but completed switches stay stable.
    method="bottomup" forecasts every customer x level series on its own (kept for comparison)."""
    if method == "bottomup":
        return forecast_pieces_bottomup(Y, origin, horizon_end, **kw)
    origin = month_start(origin)
    hist = Y.loc[:origin]
    tot = hist.T.groupby(level=0).sum().T
    tot.columns = pd.MultiIndex.from_tuples([(c, 0) for c in tot.columns])
    Ft = forecast_pieces_bottomup(tot, origin, horizon_end, **kw)
    Ft.columns = [c for c, _ in Ft.columns]
    recent = hist.iloc[-mix_months:].sum()
    share = (recent / recent.groupby(level=0).transform("sum").replace(0, np.nan)).fillna(0.0)
    return pd.DataFrame({(c, l): Ft[c] * share[(c, l)] for (c, l) in Y.columns})


def naive_pieces(Y: pd.DataFrame, origin, horizon_end) -> pd.DataFrame:
    origin = month_start(origin)
    hist = Y.loc[:origin]
    future = _future(origin, horizon_end)
    out = {}
    for col in Y.columns:
        vals = hist[col].to_dict()
        recent = hist[col].iloc[-3:].mean()
        res = {}
        for m in future:
            v = vals.get(m - pd.DateOffset(months=12), np.nan)
            v = v if v > 0 else recent
            res[m] = vals[m] = v
        out[col] = pd.Series(res)
    return pd.DataFrame(out)


MIN_PRICE_PIECES = 100  # last-3-month pieces a customer x level needs before its own rate is trusted


def price_per_cell(cube: pd.DataFrame, origin) -> pd.Series:
    """Revenue per piece per (customer, level) over the last 3 months up to origin (held flat in the forecast)."""
    origin = month_start(origin)
    R, Yv = wide(cube, "revenue").loc[:origin].iloc[-3:].sum(), wide(cube, "pieces").loc[:origin].iloc[-3:].sum()
    p = R / Yv.replace(0, np.nan)
    # a cell with almost no pieces can carry a big one-off charge (14 pieces, 415k revenue -> a "rate" of 29,631): use the network rate of its level instead
    lvl = (R.groupby(level=1).sum() / Yv.groupby(level=1).sum().replace(0, np.nan))
    lvl_rate = pd.Series(lvl.reindex(p.index.get_level_values(1)).values, index=p.index)
    thin = (Yv < MIN_PRICE_PIECES) | (p < 0) | p.isna()
    return p.where(~thin, lvl_rate).fillna(float(R.sum() / Yv.sum()) if Yv.sum() else 0.0)


def forecast_cube(cube: pd.DataFrame, origin=None, horizon_end="2027-12-01", **kw) -> pd.DataFrame:
    Y = wide(cube)
    origin = month_start(origin) if origin is not None else Y.index.max()
    F = forecast_pieces(Y, origin, horizon_end, **kw)
    rev = F * price_per_cell(cube, origin)
    long = F.stack([0, 1]).rename("pieces").to_frame().join(rev.stack([0, 1]).rename("revenue")).reset_index()
    long.columns = ["month", "customer", "service_level", "pieces", "revenue"]
    return long[long["pieces"] > 0].reset_index(drop=True)


# ---------------------------------------------------------------- backtests and error
def wape(actual, fc) -> float:
    a, f = np.asarray(actual, float), np.asarray(fc, float)
    return float(np.abs(a - f).sum() / a.sum() * 100)


def backtest_12m(cube: pd.DataFrame, origin) -> dict:
    """Forecast the 12 months after `origin` using only data up to origin; compare with what really happened."""
    Y = wide(cube)
    origin = month_start(origin)
    months = [m for m in _future(origin, origin + pd.DateOffset(months=12)) if m in Y.index]
    end = months[-1]
    return {"A": Y.loc[months], "F": forecast_pieces(Y, origin, end).loc[months], "N": naive_pieces(Y, origin, end).loc[months],
            "origin": origin, "months": months}


def _by_customer(df):
    return df.T.groupby(level=0).sum().T


def accuracy_table(bt: dict) -> pd.DataFrame:
    rows = []
    for level, fn in (("Total (all customers)", lambda d: d.sum(axis=1)), ("Customer", _by_customer), ("Customer x service level", lambda d: d)):
        a = fn(bt["A"])
        rows.append({"level": level, "model_wape": wape(a, fn(bt["F"])), "naive_wape": wape(a, fn(bt["N"]))})
    return pd.DataFrame(rows).round(1)


def adjust_loop(A: pd.DataFrame, F: pd.DataFrame, alpha_max=0.5, k=20000.0, clip=(0.4, 2.5)) -> pd.DataFrame:
    """Monthly correction: each month, compare last month's actual with the frozen forecast and nudge the next month.

    bias_s <- alpha_s * (actual/forecast) + (1 - alpha_s) * bias_s,   alpha_s = alpha_max * V/(V+k)   (small series react less)
    adjusted forecast(next month) = frozen forecast * bias_s
    """
    V = F.sum()
    alpha = alpha_max * V / (V + k)
    bias = pd.Series(1.0, index=F.columns)
    adj = F.copy()
    for i in range(1, len(F)):
        prev_f, prev_a = F.iloc[i - 1], A.iloc[i - 1]
        ratio = (prev_a / prev_f.where(prev_f > 0)).fillna(1.0).clip(0.25, 4.0)
        bias = alpha * ratio + (1 - alpha) * bias
        adj.iloc[i] = F.iloc[i] * bias.clip(*clip)
    return adj


def band_from_backtest(bt: dict, level=0.8) -> float:
    """Symmetric relative band (+/- e) for TOTAL monthly volume: e = `level` quantile of |actual/forecast - 1| in one 12-month backtest.

    Only 12 samples: treat as indicative, and widen it by hand for known events (new customers, contract changes).
    """
    r = (bt["A"].sum(axis=1) / bt["F"].sum(axis=1)).values
    return float(np.quantile(np.abs(r - 1), level))
