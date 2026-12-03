"""Tests for calendar_days. Self-contained: does not need the raw data file."""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calendar_days as cd  # noqa: E402

# Modal divisors observed in the raw file (FACT, 34 months).
OBSERVED = {
    2024: [24, 20, 20, 19, 23, 20, 25, 20, 20, 25, 20, 17],
    2025: [24, 20, 20, 24, 18, 19, 25, 20, 20, 25, 20, 21],
    2026: [20, 20, 20, 23, 18, 20, 25, 20, 25, 20],  # Jan-Oct
}
# Rule predictions (INFERENCE).
PRED_2027 = [20, 20, 24, 19, 18, 25, 20, 20, 25, 20, 20, 24]
PRED_2026_NOV_DEC = [20, 22]


class TestEaster(unittest.TestCase):
    def test_known_dates(self):
        known = {
            2000: (4, 23), 2011: (4, 24), 2019: (4, 21), 2024: (3, 31), 2025: (4, 20),
            2026: (4, 5), 2027: (3, 28), 2028: (4, 16), 2038: (4, 25), 1961: (4, 2),
        }
        for y, (m, d) in known.items():
            self.assertEqual(cd.easter(y), dt.date(y, m, d), y)


class TestHolidays(unittest.TestCase):
    def test_2025(self):
        h = cd.holidays(2025)
        self.assertIn(dt.date(2025, 4, 21), h)  # Easter Monday
        self.assertIn(dt.date(2025, 5, 29), h)  # Ascension
        self.assertIn(dt.date(2025, 6, 9), h)  # Whit Monday
        self.assertIn(dt.date(2025, 5, 5), h)  # Liberation Day (lustrum)
        self.assertNotIn(dt.date(2025, 4, 18), h)  # Good Friday is not a day off here
        self.assertNotIn(dt.date(2025, 5, 1), h)

    def test_liberation_day_only_lustrum(self):
        self.assertNotIn(dt.date(2026, 5, 5), cd.holidays(2026))
        self.assertNotIn(dt.date(2027, 5, 5), cd.holidays(2027))


class TestRule(unittest.TestCase):
    def test_observed_months(self):
        for y, vals in OBSERVED.items():
            for m, v in enumerate(vals, 1):
                self.assertEqual(cd.working_days(y, m), v, f"{y}-{m:02d}")

    def test_2027_predictions(self):
        got = [cd.working_days(2027, m) for m in range(1, 13)]
        self.assertEqual(got, PRED_2027)

    def test_2026_nov_dec(self):
        self.assertEqual([cd.working_days(2026, 11), cd.working_days(2026, 12)], PRED_2026_NOV_DEC)

    def test_wednesday_week_assignment(self):
        # Dec 2025 has 5 Wednesdays (25) minus 24/25/26 Dec and 1 Jan 2026 = 21
        self.assertEqual(cd.working_days(2025, 12), 21)
        # Jan 2026 has 4 Wednesdays and no holidays in its own weeks
        self.assertEqual(cd.working_days(2026, 1), 20)


if __name__ == "__main__":
    unittest.main()
