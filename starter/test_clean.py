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
    df = pd.DataFrame(rows, columns=["year", "month", "account", "pieces", "rate", "code"])
    df["distance"] = 0.1
    return df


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

    def test_spike_is_capped_to_the_local_level_and_normal_rows_untouched(self):
        rows = base(8, q=40_000) + [(2025, 4, "A", 600_000, 10.0, "SL11")]
        out, fx = self.quiet(rows)
        self.assertEqual(fx["spikes"]["rows"], 1)
        self.assertLess(out["q"].max(), 100_000)
        self.assertEqual(out[(out.account == "B") & (out.month == "2025-02-01")]["q"].iloc[0], 40_010)

    def test_big_but_normal_rows_of_a_churned_account_are_not_spikes(self):
        # account A runs at ~50k a month for 12 months, then churns to ~100 a month. Its 60k months are NOT spikes.
        months = [(2024, m) for m in range(1, 13)] + [(2025, m) for m in range(1, 13)]
        rows = []
        for i, (y, m) in enumerate(months):
            rows.append((y, m, "A", 60_000 if i in (0, 6) else (45_000 if i < 12 else 100), 10.0, "SL11"))
            rows.append((y, m, "B", 500, 10.0, "SL11"))
            rows.append((y, m, "C", 500, 10.0, "SL11"))
        out, fx = self.quiet(rows)
        self.assertEqual(fx["spikes"]["rows"], 0)

    def test_series_with_too_few_neighbours_is_never_capped(self):
        rows = [(2025, 1, "A", 900_000, 10.0, "SL11"), (2025, 2, "A", 100, 10.0, "SL11"), (2025, 3, "A", 100, 10.0, "SL11")] + base(3, accounts=("B", "C"))
        _, fx = self.quiet(rows)
        self.assertEqual(fx["spikes"]["rows"], 0)

    def test_only_reversal_rates_are_zeroed_other_odd_rates_are_kept(self):
        rows = base(6) + [(2025, 3, "A", 223, -28_000.0, "SL11"), (2025, 3, "B", 7, 0.0, "SL11"), (2025, 3, "C", 5, 9_000.0, "SL11"), (2025, 3, "C", 4, -40.0, "SL11")]
        out, fx = self.quiet(rows)
        self.assertEqual(fx["reversal_rows"]["rows"], 1)
        self.assertEqual(out.loc[out.q == 223, "rev"].iloc[0], 0.0)
        self.assertEqual(out.loc[out.q == 5, "rev"].iloc[0], 45_000.0)   # high rate kept
        self.assertEqual(out.loc[out.q == 4, "rev"].iloc[0], -160.0)     # small negative rate kept
        self.assertEqual(out.loc[out.q == 7, "rev"].iloc[0], 0.0)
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

    def test_negative_level_cell_moves_into_other_levels_and_total_is_kept(self):
        r = self.rows()
        r.loc[len(r)] = (pd.Timestamp(2025, 3, 1), "E", "SL11", -100.0, -400.0)  # E's SL20 cell in March is 600 pieces
        out = build(r, top=5, recent_top=0, log=lambda *_: None)
        e = out["map"].set_index("account").loc["E", "customer"]
        cube_e = out["cube"][(out["cube"].customer == e) & (out["cube"].month == "2025-03-01")]
        codes_e = out["codes"][(out["codes"].customer == e) & (out["codes"].month == "2025-03-01")]
        self.assertTrue((out["cube"].pieces > 0).all())
        self.assertAlmostEqual(cube_e.pieces.sum(), codes_e.pieces.sum())
        self.assertAlmostEqual(cube_e.revenue.sum(), codes_e.revenue.sum())
        self.assertEqual(out["floored"]["dropped_customer_months"], 0)

    def test_customer_month_with_negative_total_is_removed_from_cube_only(self):
        r = self.rows()
        r.loc[len(r)] = (pd.Timestamp(2025, 3, 1), "E", "SL11", -5000.0, -20000.0)
        out = build(r, top=5, recent_top=0, log=lambda *_: None)
        self.assertEqual(out["floored"]["dropped_customer_months"], 1)
        self.assertAlmostEqual(out["cube"].pieces.sum(), out["codes"].pieces.sum() - out["floored"]["pieces"])
        self.assertLess(out["totals"].pieces.sum(), self.rows().q.sum())  # totals keep the credit

    def test_totals_file_separates_new_format_rows(self):
        r = self.rows()
        r["newfmt"] = False
        r.loc[r.month == "2025-05-01", "newfmt"] = r.loc[r.month == "2025-05-01", "code"] == "SL11"
        out = build(r, top=5, recent_top=0, log=lambda *_: None)
        t = out["totals"].set_index("month")
        self.assertGreater(t.loc["2025-05-01", "pieces_new_format"], 0)
        self.assertTrue(bool(t.loc["2025-05-01", "mixed_format"]))
        self.assertFalse(bool(t.loc["2025-04-01", "mixed_format"]))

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
