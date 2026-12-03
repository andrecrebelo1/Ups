"""Run: python -I -m unittest discover -s starter -p 'test_*.py'"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import pandas as pd

from adapters import online_retail_to_standard, validate_schema
from attribution import aggregate_by, rank_drivers, revenue_shapley, rpp_shapley
from synth_data import make_synthetic

P0, P1 = ("2024-01-01", "2024-12-31"), ("2025-01-01", "2025-12-31")


def two_period(rows):
    """rows: (segment, pieces0, rev0, pieces1, rev1)"""
    recs = []
    for seg, v0, r0, v1, r1 in rows:
        if v0:
            recs.append({"date": pd.Timestamp("2024-06-01"), "segment": seg, "pieces": v0, "revenue": r0})
        if v1:
            recs.append({"date": pd.Timestamp("2025-06-01"), "segment": seg, "pieces": v1, "revenue": r1})
    return pd.DataFrame(recs)


class TestShapley(unittest.TestCase):
    def setUp(self):
        self.df = make_synthetic(start="2024-01-01", end="2025-12-31")

    def test_rpp_parts_sum_exactly_on_every_grouping(self):
        for by in (["segment"], ["service"], ["segment", "service"]):
            t = rpp_shapley(self.df, by, P0, P1)
            self.assertAlmostEqual(t["contribution"].sum(), t.attrs["total"], places=9)

    def test_revenue_parts_sum_exactly(self):
        t = revenue_shapley(self.df, ["segment", "service"], P0, P1)
        self.assertAlmostEqual(t["delta"].sum(), t.attrs["rev1"] - t.attrs["rev0"], delta=1.0)

    def test_pure_price_rise_is_all_rate(self):
        t = rpp_shapley(two_period([("a", 100, 1000, 100, 1100), ("b", 50, 500, 50, 550)]), ["segment"], P0, P1)
        self.assertAlmostEqual(t["mix"].sum(), 0, places=9)
        self.assertGreater(t["rate"].sum(), 0)

    def test_pure_mix_shift_is_all_mix(self):
        t = rpp_shapley(two_period([("cheap", 80, 400, 50, 250), ("dear", 20, 400, 50, 1000)]), ["segment"], P0, P1)
        self.assertAlmostEqual(t["rate"].sum(), 0, places=9)
        self.assertGreater(t["mix"].sum(), 0)

    def test_losing_a_cheap_cell_gives_positive_mix_for_it(self):
        # cheap (RPP 5) loses share, dear (RPP 20) gains share -> both mix terms push RPP UP
        t = rpp_shapley(two_period([("cheap", 80, 400, 50, 250), ("dear", 20, 400, 50, 1000)]), ["segment"], P0, P1)
        self.assertGreater(t.loc["cheap", "mix"], 0)
        self.assertGreater(t.loc["dear", "mix"], 0)

    def test_antisymmetric_when_periods_swapped(self):
        df = two_period([("a", 100, 1000, 80, 960), ("b", 50, 500, 90, 1300)])
        fwd, rev = rpp_shapley(df, ["segment"], P0, P1), rpp_shapley(df, ["segment"], P1, P0)
        for c in ("rate", "mix"):
            self.assertAlmostEqual(fwd[c].sum(), -rev[c].sum(), places=9)

    def test_new_cell_lands_in_mix_and_still_sums(self):
        t = rpp_shapley(two_period([("a", 100, 1000, 60, 600), ("new", 0, 0, 40, 800)]), ["segment"], P0, P1)
        self.assertAlmostEqual(t["contribution"].sum(), t.attrs["total"], places=9)
        self.assertAlmostEqual(t.loc["new", "rate"], 0, places=9)
        self.assertGreater(t.loc["new", "mix"], 0)


class TestRankDrivers(unittest.TestCase):
    def test_structure_and_ordering(self):
        df = make_synthetic(start="2024-01-01", end="2025-12-31")
        res = rank_drivers(df, ["segment", "service"], P0, P1, top_k=2)
        self.assertEqual({r["dimension"] for r in res}, {"segment", "service"})
        self.assertGreaterEqual(res[0]["surprise"], res[1]["surprise"])
        for r in res:
            self.assertLessEqual(len(r["elements"]), 2)
            mags = [abs(e["contribution"]) for e in r["elements"]]
            self.assertEqual(mags, sorted(mags, reverse=True))


class TestConsistencyAcrossDimensions(unittest.TestCase):
    def test_rate_and_mix_totals_match_for_every_dimension(self):
        df = make_synthetic(start="2024-01-01", end="2025-12-31")
        full = rpp_shapley(df, ["segment", "service"], P0, P1)
        for lvl in ("segment", "service"):
            a = aggregate_by(full, lvl)
            self.assertAlmostEqual(a["rate"].sum(), full["rate"].sum(), places=9)
            self.assertAlmostEqual(a["mix"].sum(), full["mix"].sum(), places=9)
            self.assertAlmostEqual(a["contribution"].sum(), full.attrs["total"], places=9)

    def test_rank_drivers_rate_sums_agree_across_dimensions(self):
        df = make_synthetic(start="2024-01-01", end="2025-12-31")
        res = rank_drivers(df, ["segment", "service"], P0, P1, top_k=10, coverage=1.0)
        rates = [sum(e["rate"] for e in r["elements"]) for r in res]
        self.assertAlmostEqual(rates[0], rates[1], places=9)


class TestAdapters(unittest.TestCase):
    def test_online_retail_mapping_drops_returns_and_builds_schema(self):
        raw = pd.DataFrame(
            {
                "Invoice": ["1", "2", "C3", "4"], "StockCode": ["A", "B", "A", "C"],
                "Quantity": [2, 3, -1, 5], "InvoiceDate": ["2010-01-04 10:00"] * 4,
                "Price": [1.0, 5.0, 1.0, 20.0], "Customer ID": [1, 2, 3, 4],
                "Country": ["United Kingdom", "France", "United Kingdom", "Australia"],
            }
        )
        out = online_retail_to_standard(raw)
        self.assertEqual(list(out.columns), ["date", "segment", "service", "pieces", "revenue"])
        self.assertEqual(out["pieces"].sum(), 10)  # the return (C3) is gone
        self.assertAlmostEqual(out["revenue"].sum(), 2 * 1 + 3 * 5 + 5 * 20)
        self.assertEqual(set(out["segment"]), {"UK", "EU", "RoW"})

    def test_validate_schema_gives_friendly_error(self):
        with self.assertRaises(ValueError):
            validate_schema(pd.DataFrame({"date": ["2024-01-01"], "pieces": [1]}))


if __name__ == "__main__":
    unittest.main()
