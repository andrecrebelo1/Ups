"""Run: python -I -m unittest discover -s starter -p 'test_*.py'"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import numpy as np
import pandas as pd

from changepoint import detect_mean_shifts
from explain import verify_numbers
from forecast import calendar_ols, daily_series, rolling_backtest, seasonal_naive
from pvm import pvm_bridge
from synth_data import make_synthetic


class TestPVM(unittest.TestCase):
    def setUp(self):
        self.df = make_synthetic(start="2024-01-01", end="2025-12-31")
        self.p0, self.p1 = ("2024-01-01", "2024-12-31"), ("2025-01-01", "2025-12-31")

    def test_revenue_bridge_sums_exactly(self):
        for by in (["segment"], ["service"], ["segment", "service"]):
            b = pvm_bridge(self.df, by, self.p0, self.p1)["revenue_bridge"]
            self.assertAlmostEqual(b["volume"] + b["mix"] + b["rate"], b["delta"], delta=1.0)

    def test_rpp_bridge_sums_exactly(self):
        r = pvm_bridge(self.df, ["segment", "service"], self.p0, self.p1)["rpp_bridge"]
        self.assertAlmostEqual(r["rate"] + r["mix"], r["delta"], places=6)

    def test_pure_price_rise_has_zero_mix_and_volume(self):
        d = pd.DataFrame({"date": pd.to_datetime(["2024-01-01", "2025-01-01"] * 2),
                          "segment": ["a", "a", "b", "b"], "pieces": [100, 100, 50, 50],
                          "revenue": [1000, 1100, 1000, 1100]})
        b = pvm_bridge(d, ["segment"], ("2024-01-01", "2024-12-31"), ("2025-01-01", "2025-12-31"))
        self.assertAlmostEqual(b["revenue_bridge"]["volume"], 0, places=6)
        self.assertAlmostEqual(b["revenue_bridge"]["mix"], 0, places=6)
        self.assertAlmostEqual(b["revenue_bridge"]["rate"], 200, places=6)

    def test_pure_mix_shift_moves_rpp_without_rate(self):
        d = pd.DataFrame({"date": pd.to_datetime(["2024-01-01"] * 2 + ["2025-01-01"] * 2),
                          "segment": ["cheap", "dear"] * 2, "pieces": [80, 20, 50, 50],
                          "revenue": [80 * 5, 20 * 20, 50 * 5, 50 * 20]})
        r = pvm_bridge(d, ["segment"], ("2024-01-01", "2024-12-31"), ("2025-01-01", "2025-12-31"))["rpp_bridge"]
        self.assertAlmostEqual(r["rate"], 0, places=9)
        self.assertGreater(r["mix"], 0)


class TestForecast(unittest.TestCase):
    def test_calendar_model_beats_naive_on_seasonal_data(self):
        y = daily_series(make_synthetic()).set_index("date")["pieces"]
        bt = rolling_backtest(y, {"naive": seasonal_naive, "ols": calendar_ols}, horizon=28, n_folds=6)
        m = bt.groupby("model")["wape"].mean()
        self.assertLess(m["ols"], m["naive"])


class TestChangePoint(unittest.TestCase):
    def test_finds_one_step_change_and_not_noise(self):
        rng = np.random.default_rng(0)
        idx = pd.date_range("2024-01-07", periods=120, freq="W")
        step = pd.Series(np.r_[rng.normal(10, .1, 60), rng.normal(11, .1, 60)], index=idx)
        cps = detect_mean_shifts(step)
        self.assertEqual(len(cps), 1)
        self.assertLess(abs((cps[0]["date"] - idx[60]).days), 21)
        self.assertEqual(detect_mean_shifts(pd.Series(rng.normal(10, .1, 120), index=idx)), [])


class TestGuardrail(unittest.TestCase):
    def test_flags_invented_numbers(self):
        facts = {"volume_change_pct": -3.3, "rpp": {"delta": 0.64}}
        self.assertEqual(verify_numbers("Volume fell 3.3% while RPP rose $0.64.", facts), [])
        self.assertEqual(verify_numbers("Volume fell 7.9%.", facts), [7.9])


if __name__ == "__main__":
    unittest.main()
