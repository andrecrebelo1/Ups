"""Run: python -I -m unittest discover -s starter -p 'test_*.py'"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import pandas as pd

from to_cube import build_cube

RAW = """Ship Date;Account;Service;Packages;Revenue
03/01/2025;Acme BV;1;100;"1.500,50"
15/01/2025;Acme BV;1;50;"750,25"
20/01/2025;Acme BV;3;200;"1.000,00"
05/02/2025;Zeta Ltd;2;10;"120,00"
07/02/2025;Zeta Ltd;SL9;10;"90,00"
10/03/2025;Acme BV;1;-5;"-70,00"
12/03/2025;Zeta Ltd;2;30;"360,00"
"""


class TestToCube(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.f = self.tmp / "raw.csv"
        self.f.write_text(RAW)
        self.logs = []

    def run_build(self, **kw):
        args = dict(date="Ship Date", customer="Account", level="Service", pieces="Packages", revenue="Revenue",
                    sep=";", decimal=",", thousands=".", dayfirst=True, log=self.logs.append)
        args.update(kw)
        return build_cube(self.f, **args)

    def test_aggregates_to_month_customer_level_with_european_numbers(self):
        cube, _ = self.run_build(anonymize=False)
        a = cube[(cube.customer == "Acme BV") & (cube.service_level == 1) & (cube.month == "2025-01-01")].iloc[0]
        self.assertEqual(a.pieces, 150)
        self.assertAlmostEqual(a.revenue, 2250.75)
        self.assertEqual(list(cube.columns), ["month", "customer", "service_level", "pieces", "revenue"])

    def test_bad_levels_are_dropped_and_reported(self):
        cube, _ = self.run_build(anonymize=False)
        self.assertTrue(set(cube.service_level) <= {1, 2, 3})
        self.assertTrue(any("not 1/2/3" in m for m in self.logs))

    def test_level_map_rescues_text_levels(self):
        cube, _ = self.run_build(anonymize=False, level_map={"SL9": 3, "1": 1, "2": 2, "3": 3})
        self.assertIn(3, set(cube[cube.customer == "Zeta Ltd"].service_level))

    def test_negative_months_removed(self):
        cube, _ = self.run_build(anonymize=False)
        self.assertTrue((cube.pieces > 0).all())

    def test_anonymises_by_size_and_hides_names(self):
        cube, mapping = self.run_build()
        self.assertEqual(set(cube.customer), {"C-001", "C-002"})
        self.assertEqual(mapping.set_index("customer").loc["Acme BV", "anon"], "C-001")  # largest first
        self.assertNotIn("Acme", cube.to_csv())

    def test_gap_month_is_flagged(self):
        self.run_build(anonymize=False)
        raw = RAW.replace("05/02/2025", "05/04/2025").replace("07/02/2025", "07/04/2025")
        self.f.write_text(raw)
        self.logs.clear()
        self.run_build(anonymize=False)
        self.assertTrue(any("NO volume" in m for m in self.logs))


if __name__ == "__main__":
    unittest.main()
