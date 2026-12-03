"""Tiny dependency-free change-point detector (binary segmentation on the mean).

Use for: "did the volume trend / RPP level shift, and when?". Run on WEEKLY, de-seasonalised
(log) series or on RPP. For production-grade use `pip install ruptures` (PELT) - same idea.
Penalty matters a lot: tune it so you do not flag every wiggle (false positives kill trust).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _sse(x: np.ndarray) -> float:
    return float(((x - x.mean()) ** 2).sum()) if len(x) else 0.0


def detect_mean_shifts(s: pd.Series, min_size=6, penalty_mult=4.0, max_cp=6) -> list[dict]:
    x = s.values.astype(float)
    sigma2 = np.var(np.diff(x)) / 2 if len(x) > 3 else 1.0  # robust-ish noise estimate
    penalty = penalty_mult * sigma2 * np.log(max(len(x), 2))
    cps: list[int] = []

    def split(lo: int, hi: int):
        if hi - lo < 2 * min_size or len(cps) >= max_cp:
            return
        base, best, best_k = _sse(x[lo:hi]), 0.0, None
        for k in range(lo + min_size, hi - min_size + 1):
            gain = base - _sse(x[lo:k]) - _sse(x[k:hi])
            if gain > best:
                best, best_k = gain, k
        if best_k is not None and best > penalty:
            cps.append(best_k)
            split(lo, best_k)
            split(best_k, hi)

    split(0, len(x))
    out = []
    bounds = [0] + sorted(cps) + [len(x)]
    for k in sorted(cps):
        i = bounds.index(k)
        before, after = x[bounds[i - 1] : k].mean(), x[k : bounds[i + 1]].mean()
        out.append({"date": s.index[k], "before": before, "after": after, "change_pct": (after / before - 1) * 100})
    return out
