"""Run: python -I -m unittest discover -s starter -p 'test_*.py'"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import pandas as pd

from customer_forecast import forecast_cube
from holdout import make, score
from synth_customers import make_customers


class TestHoldout(unittest.TestCase):
    def test_make_hides_the_last_months_and_scoring_is_fair(self):
        tmp = Path(tempfile.mkdtemp())
        cube_path = tmp / "cube.csv"
        cube = make_customers()
        cube.to_csv(cube_path, index=False)
        cut, _ = make(cube_path, 3, tmp)
        train, hold = pd.read_csv(tmp / "train_cube.csv", parse_dates=["month"]), pd.read_csv(tmp / "holdout_secret.csv", parse_dates=["month"])
        self.assertLess(train["month"].max(), hold["month"].min())
        self.assertEqual(hold["month"].nunique(), 3)
        fc = forecast_cube(train, horizon_end=hold["month"].max())
        fc.to_csv(tmp / "fc.csv", index=False)
        good = score(tmp / "fc.csv", tmp / "holdout_secret.csv", tmp / "train_cube.csv")
        zero = pd.DataFrame(columns=["month", "customer", "service_level", "pieces", "revenue"])
        zero.to_csv(tmp / "zero.csv", index=False)
        bad = score(tmp / "zero.csv", tmp / "holdout_secret.csv", tmp / "train_cube.csv")
        g = good[(good.scope == "all customers") & (good.level == "Customer")].wape.iloc[0]
        b = bad[(bad.scope == "all customers") & (bad.level == "Customer")].wape.iloc[0]
        self.assertLess(g, 40)
        self.assertEqual(b, 100.0)                       # no forecast = 100% error, so teams cannot game it by skipping hard customers
        self.assertEqual(set(good.scope), {"all customers", "existing customers"})


if __name__ == "__main__":
    unittest.main()
