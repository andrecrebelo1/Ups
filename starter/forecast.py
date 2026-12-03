"""Baseline forecasting + honest backtesting (numpy/pandas only).

Why this file exists: in the first 2 hours you need a *defensible* number fast.
- seasonal_naive  : the benchmark every other model must beat.
- calendar_ols    : trend + weekday + annual Fourier + peak-season dummies via least squares.
Upgrade path (see docs/02): LightGBM (mlforecast) and zero-shot Chronos-2 with covariates.
Everything is scored with rolling-origin backtests - never a single random split.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def daily_series(df: pd.DataFrame, by: list[str] | None = None, col="pieces") -> pd.DataFrame:
    keys = ["date"] + (by or [])
    return df.groupby(keys, as_index=False)[col].sum()


def _features(dates: pd.DatetimeIndex, t0: pd.Timestamp) -> np.ndarray:
    t = (dates - t0).days.values.astype(float)
    dow = np.eye(7)[dates.dayofweek.values]
    doy = dates.dayofyear.values
    four = np.column_stack([f(2 * np.pi * k * doy / 365.25) for k in (1, 2, 3) for f in (np.sin, np.cos)])
    peak = ((doy >= 316) & (doy <= 358)).astype(float)[:, None]  # ~Nov 12 - Dec 24
    return np.column_stack([np.ones(len(dates)), t / 365.25, dow[:, 1:], four, peak])


def seasonal_naive(y: pd.Series, horizon_dates: pd.DatetimeIndex, lag_days=7) -> pd.Series:
    last = y.iloc[-lag_days:].values
    return pd.Series(np.resize(last, len(horizon_dates)), index=horizon_dates)


def calendar_ols(y: pd.Series, horizon_dates: pd.DatetimeIndex, log=True, train_days=730) -> pd.Series:
    y = y.iloc[-train_days:]
    t0 = y.index[0]
    X, target = _features(y.index, t0), (np.log1p(y.values) if log else y.values)
    beta, *_ = np.linalg.lstsq(X, target, rcond=None)
    pred = _features(horizon_dates, t0) @ beta
    return pd.Series(np.expm1(pred) if log else pred, index=horizon_dates)


def wape(actual, pred) -> float:
    actual, pred = np.asarray(actual, float), np.asarray(pred, float)
    return float(np.abs(actual - pred).sum() / np.abs(actual).sum() * 100)


def bias(actual, pred) -> float:
    actual, pred = np.asarray(actual, float), np.asarray(pred, float)
    return float((pred.sum() - actual.sum()) / actual.sum() * 100)


def rolling_backtest(y: pd.Series, models: dict, horizon=28, n_folds=8, step=28) -> pd.DataFrame:
    """Expanding-window rolling-origin backtest. Returns per-fold WAPE/bias per model."""
    rows, residuals = [], {m: [] for m in models}
    end = len(y)
    for k in range(n_folds, 0, -1):
        cut = end - horizon - (k - 1) * step
        train, test = y.iloc[:cut], y.iloc[cut : cut + horizon]
        for name, fn in models.items():
            p = fn(train, test.index)
            rows.append({"fold": n_folds - k, "model": name, "wape": wape(test, p), "bias": bias(test, p)})
            residuals[name].append((test.values / np.maximum(p.values, 1e-9)))
    out = pd.DataFrame(rows)
    out.attrs["ratios"] = {m: np.concatenate(v) for m, v in residuals.items()}
    return out


def intervals_from_backtest(point: pd.Series, ratios: np.ndarray, level=0.8) -> pd.DataFrame:
    """Empirical split-conformal-style band using backtest actual/pred ratios (weekday volume only).

    Honest caveat: assumes the error distribution is stable; widen it around known regime breaks.
    """
    lo_q, hi_q = (1 - level) / 2, 1 - (1 - level) / 2
    r = ratios[np.isfinite(ratios) & (ratios > 0.2)]
    return pd.DataFrame({"p50": point, "lo": point * np.quantile(r, lo_q), "hi": point * np.quantile(r, hi_q)})
