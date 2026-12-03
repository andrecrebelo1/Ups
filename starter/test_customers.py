"""Run: python -I -m unittest discover -s starter -p 'test_*.py'"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import numpy as np
import pandas as pd

from customer_analysis import customer_bridge, movers, operating_days, switchers, watchlist
from customer_forecast import (_by_customer, accuracy_table, adjust_loop, backtest_12m, forecast_cube, forecast_pieces,
                               naive_pieces, wape, wide)
from synth_customers import make_customers

P0, P1 = ("2024-11-01", "2025-10-01"), ("2025-11-01", "2026-10-01")


def frame(rows):
    """rows: (month, customer, level, pieces, revenue)"""
    return pd.DataFrame(rows, columns=["month", "customer", "service_level", "pieces", "revenue"]).assign(month=lambda d: pd.to_datetime(d["month"]))


class TestBridge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cube = make_customers()

    def parts(self, br):
        return br[["volume_effect", "switch_effect", "rate_effect"]].sum().sum(), br["rev1"].sum() - br["rev0"].sum()

    def test_three_parts_add_up_exactly_on_simulated_data(self):
        parts, total = self.parts(customer_bridge(self.cube, P0, P1))
        self.assertAlmostEqual(parts, total, delta=0.5)

    def test_identity_holds_with_new_customer_churn_and_new_level(self):
        cube = frame([
            ("2025-01-01", "A", 1, 100, 1700), ("2025-01-01", "A", 3, 100, 800),       # A: level 1+3 before
            ("2026-01-01", "A", 1, 40, 700), ("2026-01-01", "A", 2, 120, 1500), ("2026-01-01", "A", 3, 100, 830),  # new level 2, mix moves
            ("2025-01-01", "GONE", 2, 200, 2400),                                    # churned
            ("2026-01-01", "NEW", 1, 50, 900),                                       # new customer
        ])
        br = customer_bridge(cube, ("2025-01-01", "2025-01-01"), ("2026-01-01", "2026-01-01"))
        parts, total = self.parts(br)
        self.assertAlmostEqual(parts, total, places=6)
        self.assertAlmostEqual(br.loc["NEW", "switch_effect"], 0, places=9)
        self.assertAlmostEqual(br.loc["GONE", "switch_effect"], 0, places=9)

    def test_pure_cases(self):
        vol = frame([("2025-01-01", "A", 1, 100, 1000), ("2026-01-01", "A", 1, 150, 1500)])  # same price, more pieces
        b = customer_bridge(vol, ("2025-01-01",) * 2, ("2026-01-01",) * 2)
        self.assertAlmostEqual(b.loc["A", "volume_effect"], 500, places=6)
        self.assertAlmostEqual(b.loc["A", "switch_effect"] + b.loc["A", "rate_effect"], 0, places=6)
        sw = frame([("2025-01-01", "A", 1, 50, 900), ("2025-01-01", "A", 3, 50, 400),
                    ("2026-01-01", "A", 1, 10, 180), ("2026-01-01", "A", 3, 90, 720)])      # same 100 pieces, 40 move 1 -> 3
        b = customer_bridge(sw, ("2025-01-01",) * 2, ("2026-01-01",) * 2)
        self.assertAlmostEqual(b.loc["A", "volume_effect"], 0, places=6)
        self.assertAlmostEqual(b.loc["A", "rate_effect"], 0, places=6)
        self.assertLess(b.loc["A", "switch_effect"], 0)
        self.assertGreater(b.loc["A", "level_shift"], 0)  # moved to lower priority
        rate = frame([("2025-01-01", "A", 1, 100, 1000), ("2026-01-01", "A", 1, 100, 1100)])
        b = customer_bridge(rate, ("2025-01-01",) * 2, ("2026-01-01",) * 2)
        self.assertAlmostEqual(b.loc["A", "rate_effect"], 100, places=6)


class TestSignals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cube = make_customers()
        cls.br = customer_bridge(cls.cube, P0, P1)

    def test_movers_rank_by_absolute_pieces_and_expose_the_percent_trap(self):
        m = movers(self.br)
        self.assertEqual(m["growers"].index[0], "C-01")
        self.assertIn("C-02", list(m["decliners"].index[:3]))
        self.assertIn("C-04", list(m["pct_trap"].index))          # huge %, tiny volume
        self.assertNotIn("C-04", list(m["growers"].index[:5]))    # ...so it is NOT a top grower in pieces/day

    def test_switchers_find_the_flat_volume_downgrade_first(self):
        s = switchers(self.br)
        self.assertEqual(s.index[0], "C-03")
        self.assertEqual(s.loc["C-03", "direction"], "downgrade")
        self.assertLess(s.loc["C-03", "switch_effect"], 0)
        self.assertEqual(s.loc["C-05", "direction"], "upgrade")
        self.assertLess(abs(self.br.loc["C-03", "d_ppd"]), 0.02 * self.br.loc["C-03", "ppd0"])  # volume is flat

    def test_watchlist_contains_the_planted_customers_with_reasons(self):
        w = watchlist(self.br)
        names = {i["customer"] for i in w}
        self.assertTrue({"C-01", "C-03"} <= names)
        self.assertTrue(all(i["reasons"] for i in w))

    def test_operating_days_are_plausible(self):
        d = operating_days(pd.date_range("2026-01-01", periods=12, freq="MS"))
        self.assertTrue(((d >= 19) & (d <= 23)).all())


class TestForecast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cube = make_customers()

    def test_no_leakage_future_data_cannot_change_a_forecast(self):
        origin = pd.Timestamp("2025-10-01")
        full, trunc = wide(self.cube), wide(self.cube[self.cube["month"] <= origin])
        for method in ("topdown", "bottomup"):
            a = forecast_pieces(full, origin, "2026-10-01", method=method)
            b = forecast_pieces(trunc, origin, "2026-10-01", method=method)
            pd.testing.assert_frame_equal(a, b)

    def test_a_finished_service_switch_is_not_extrapolated_as_growth(self):
        fc = forecast_cube(self.cube, horizon_end="2027-12-01")
        c3_2027 = fc[(fc["customer"] == "C-03") & (fc["month"].dt.year == 2027)]["pieces"].sum()
        last12 = self.cube[(self.cube["customer"] == "C-03") & (self.cube["month"] >= "2025-11-01")]["pieces"].sum()
        self.assertLess(abs(c3_2027 / last12 - 1), 0.10)                      # flat customer stays flat

    def test_model_beats_seasonal_naive_at_customer_level_on_simulated_trends(self):
        t = accuracy_table(backtest_12m(self.cube, "2025-10-01"))
        row = t[t["level"] == "Customer"].iloc[0]
        self.assertLess(row["model_wape"], row["naive_wape"])
        self.assertGreater(t[t["level"] == "Customer"].iloc[0]["model_wape"], t.iloc[0]["model_wape"])  # customer error > total error

    def test_forecast_horizon_and_churned_customer(self):
        fc = forecast_cube(self.cube, horizon_end="2027-12-01")
        self.assertEqual(fc["month"].min(), pd.Timestamp("2026-11-01"))
        self.assertEqual(fc["month"].max(), pd.Timestamp("2027-12-01"))
        self.assertNotIn("C-08", set(fc["customer"]))              # churned: not forecast
        self.assertTrue((fc["pieces"] > 0).all())

    def test_adjust_loop_is_neutral_when_perfect_and_corrects_a_bias(self):
        idx = pd.date_range("2026-01-01", periods=6, freq="MS")
        F = pd.DataFrame({("X", 1): np.full(6, 50000.0)}, index=idx)
        pd.testing.assert_frame_equal(adjust_loop(F.copy(), F), F)
        A = F * 1.2                                                  # customer actually runs 20% above forecast
        adj = adjust_loop(A, F)
        self.assertEqual(adj.iloc[0, 0], F.iloc[0, 0])               # first month cannot be adjusted yet
        self.assertGreater(adj.iloc[-1, 0], F.iloc[-1, 0])
        self.assertLess(abs(adj.iloc[-1, 0] - A.iloc[-1, 0]), abs(F.iloc[-1, 0] - A.iloc[-1, 0]))


class TestBriefs(unittest.TestCase):
    def test_all_department_briefs_pass_the_number_check(self):
        from run_all import compute
        r = compute(make_customers())
        self.assertEqual(r["verify"]["ungrounded"], [])
        self.assertEqual(set(r["briefs"]), {"Operations", "Engineering", "Finance", "Marketing"})


if __name__ == "__main__":
    unittest.main()
