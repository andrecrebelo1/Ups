"""Run: python -I -m unittest discover -s starter -p 'test_*.py'"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import numpy as np
import pandas as pd

from clean_data import PROXY_LEVEL_MAP, build, clean, run


def frame(rows):
    return pd.DataFrame(rows, columns=["year", "month", "account", "pieces", "rate", "code"])


def base(n_months=6, accounts=("A", "B", "C"), q=100, rate=10.0, code="SL11"):
    return [(2025, m, a, q + i * 10, rate, code) for m in range(1, n_months + 1) for i, a in enumerate(accounts)]


class TestClean(unittest.TestCase):
    def quiet(self, rows, **kw):
        return clean(frame(rows), log=lambda *_: None, **kw)

    def test_partial_last_month_dropped(self):
        rows = base(6) + [(2025, 7, a, 100, 10.0, "SL11") for a in "A"]  # month 7 has 1 row vs 3
        out, fx = self.quiet(rows)
        self.assertEqual(out["month"].max(), pd.Timestamp("2025-06-01"))
        self.assertEqual(fx["partial_month"]["month"], "2025-07")

    def test_full_last_month_kept(self):
        out, fx = self.quiet(base(6))
        self.assertEqual(out["month"].max(), pd.Timestamp("2025-06-01"))
        self.assertIsNone(fx["partial_month"])

    def test_spike_is_capped_and_normal_rows_untouched(self):
        rows = base(8, q=40_000) + [(2025, 4, "A", 600_000, 10.0, "SL11")]
        out, fx = self.quiet(rows)
        self.assertEqual(fx["spikes"]["rows"], 1)
        self.assertLess(out["q"].max(), 200_000)
        normal = out[(out.account == "B") & (out.month == "2025-02-01")]["q"].iloc[0]
        self.assertEqual(normal, 40_010)

    def test_bad_rates_are_repaired_but_pieces_are_kept(self):
        rows = base(6) + [(2025, 3, "A", 50, -28_000.0, "SL11"), (2025, 3, "B", 7, 0.0, "SL11"), (2025, 3, "C", 5, 9_000.0, "SL11")]
        out, fx = self.quiet(rows)
        self.assertEqual(fx["bad_rate_rows"], 3)
        bad = out[(out.month == "2025-03-01") & (out.q.isin([50, 7, 5]))]
        self.assertTrue(((bad["rev"] / bad["q"]) == 10.0).all())  # replaced by the code's normal rate
        self.assertEqual(int(out["q"].sum()), int(sum(r[3] for r in rows)))

    def test_credits_stay_negative_in_rows(self):
        rows = base(6) + [(2025, 2, "A", -30, 10.0, "SL11")]
        out, _ = self.quiet(rows)
        self.assertEqual(int((out.q < 0).sum()), 1)
        self.assertAlmostEqual(out.loc[out.q < 0, "rev"].iloc[0], -300.0)

    def test_unreadable_rows_are_counted(self):
        rows = base(6) + [(2025, 13, "A", 5, 1.0, "SL11"), (2025, 2, "A", "x", 1.0, "SL11")]
        _, fx = self.quiet(rows)
        self.assertEqual(fx["unreadable_rows_dropped"], 2)


class TestBuild(unittest.TestCase):
    def rows(self):
        r = []
        for m in range(1, 13):
            for i, a in enumerate(["A", "B", "C", "D", "E"]):
                r.append((pd.Timestamp(2025, m, 1), a, "SL11" if i % 2 else "SL20", 1000 - i * 100, 5000.0 - i * 400))
        r.append((pd.Timestamp(2025, 5, 1), "A", "SL11", 50.0, 600.0))  # duplicate key for A/SL11? A uses SL20; this is a new key
        r.append((pd.Timestamp(2025, 5, 1), "B", "SL11", 10.0, 70.0))   # duplicate key with B/SL11
        return pd.DataFrame(r, columns=["month", "account", "code", "q", "rev"])

    def test_conservation_top_n_other_and_levels(self):
        out = build(self.rows(), top=2, recent_top=0, log=lambda *_: None)
        self.assertEqual(set(out["cube"].customer), {"C-0001", "C-0002", "OTHER"})
        self.assertAlmostEqual(out["cube"].pieces.sum(), self.rows().q.sum())
        self.assertAlmostEqual(out["cube"].revenue.sum(), self.rows().rev.sum())
        self.assertAlmostEqual(out["codes"].pieces.sum(), self.rows().q.sum())
        self.assertTrue(set(out["cube"].service_level) <= {1, 2, 3})
        self.assertEqual(out["kept"], 2)

    def test_duplicate_keys_are_summed(self):
        out = build(self.rows(), top=5, recent_top=0, log=lambda *_: None)
        c = out["codes"]
        b = c[(c.month == "2025-05-01") & (c.service_code == "SL11")]
        self.assertAlmostEqual(b.loc[b.customer == out["map"].set_index("account").loc["B", "customer"], "pieces"].iloc[0], 910.0)

    def test_ranking_is_deterministic_largest_first(self):
        a = build(self.rows(), top=3, recent_top=0, log=lambda *_: None)["map"]
        b = build(self.rows().sample(frac=1, random_state=1), top=3, recent_top=0, log=lambda *_: None)["map"]
        pd.testing.assert_frame_equal(a.reset_index(drop=True), b.reset_index(drop=True))
        self.assertEqual(a.iloc[0].account, "A")

    def test_recent_top_adds_a_new_big_account(self):
        months = pd.date_range("2024-01-01", periods=24, freq="MS")
        r = pd.DataFrame([(m, a, "SL11", 1000.0 - 100 * i, 5000.0) for m in months for i, a in enumerate("ABC")], columns=["month", "account", "code", "q", "rev"])
        new = pd.DataFrame([(m, "NEW", "SL11", 2500.0, 12000.0) for m in months[-5:]], columns=r.columns)  # 12,500 pieces: below A's 24,000 overall, above it in the last 12 months
        only_history = build(pd.concat([r, new]), top=2, recent_top=0, log=lambda *_: None)
        both = build(pd.concat([r, new]), top=2, recent_top=2, log=lambda *_: None)
        self.assertNotIn("NEW", set(only_history["map"].account))
        self.assertIn("NEW", set(both["map"].account))

    def test_negative_cells_are_floored_in_cube_only(self):
        r = self.rows()
        r.loc[len(r)] = (pd.Timestamp(2025, 3, 1), "E", "SL11", -5000.0, -20000.0)
        out = build(r, top=5, recent_top=0, log=lambda *_: None)
        self.assertTrue((out["cube"].pieces >= 0).all())
        self.assertEqual(out["floored"]["cells"], 1)
        self.assertLess(out["totals"].pieces.sum(), self.rows().q.sum())  # totals keep the credit

    def test_zero_piece_cells_are_removed_so_no_rate_is_undefined(self):
        r = self.rows()
        r.loc[len(r)] = (pd.Timestamp(2025, 3, 1), "E", "SL20", -1000.0, -3000.0)  # E uses SL20; nets that cell to a small value
        net = r[(r.account == "E") & (r.month == "2025-03-01") & (r.code == "SL20")][["q", "rev"]].sum()
        r.loc[len(r)] = (pd.Timestamp(2025, 3, 1), "E", "SL20", -net.q, 123.0)  # now exactly zero pieces, non-zero revenue
        out = build(r, top=5, recent_top=0, log=lambda *_: None)
        self.assertTrue((out["cube"].pieces > 0).all())

    def test_unknown_code_stops_the_run(self):
        r = self.rows()
        r.loc[0, "code"] = "SL99"
        with self.assertRaises(SystemExit):
            build(r, top=5, recent_top=0, log=lambda *_: None)

    def test_proxy_map_covers_all_21_codes(self):
        self.assertEqual(set(PROXY_LEVEL_MAP), {f"SL{i:02d}" for i in range(1, 22)})
        self.assertEqual(set(PROXY_LEVEL_MAP.values()), {1, 2, 3})


class TestRunEndToEnd(unittest.TestCase):
    def test_run_writes_files_and_is_reproducible(self):
        tmp = Path(tempfile.mkdtemp())
        rng = np.random.default_rng(0)
        rows = []
        for y, m in [(2024, i) for i in range(1, 13)] + [(2025, i) for i in range(1, 7)]:
            for a in range(30):
                rows.append((y, m, f"acct{a}", int(rng.integers(5, 500)) * (30 - a), float(rng.uniform(5, 30)), f"SL{[11, 10, 20][a % 3]}"))
        pd.DataFrame(rows, columns=["Year", "Month", "Account Name", "Package Quantity", "RPP ¥", "Billing Serv Commitment Typ Desc"]).to_csv(tmp / "raw.csv", index=False)
        m1, _ = run(tmp / "raw.csv", tmp / "o1", top=10, recent_top=5, log=lambda *_: None)
        m2, _ = run(tmp / "raw.csv", tmp / "o2", top=10, recent_top=5, log=lambda *_: None)
        self.assertEqual(m1["sha256"], m2["sha256"])
        self.assertTrue((tmp / "o1" / "cube.csv").exists())
        cube = pd.read_csv(tmp / "o1" / "cube.csv")
        self.assertEqual(list(cube.columns), ["month", "customer", "service_level", "pieces", "revenue"])
        self.assertNotIn("acct", cube.to_csv())
        self.assertIn("PASS", (tmp / "o1" / "cleaning_report.txt").read_text())


if __name__ == "__main__":
    unittest.main()
