import unittest
from datetime import date
from bondengine.daycount import year_fraction, day_count, days_30_360
from bondengine.calendar_ import Calendar
from bondengine.schedule import add_months, build_schedule


class DayCount(unittest.TestCase):
    def test_isda_reference_example(self):  # ISDA 2006 definitions example
        self.assertAlmostEqual(year_fraction("ACT/ACT ISDA", date(2003, 11, 1), date(2004, 5, 1)),
                               61 / 365 + 121 / 366, places=12)

    def test_30_360_bond_basis_vs_euro(self):
        self.assertEqual(days_30_360(date(2007, 1, 31), date(2007, 2, 28)), 28)
        self.assertEqual(days_30_360(date(2007, 1, 30), date(2007, 3, 31)), 60)   # d2 -> 30
        self.assertEqual(days_30_360(date(2007, 1, 15), date(2007, 3, 31)), 76)   # d2 stays 31
        self.assertEqual(days_30_360(date(2007, 1, 15), date(2007, 3, 31), True), 75)  # 30E

    def test_act_conventions(self):
        s, e = date(2024, 1, 1), date(2025, 1, 1)
        self.assertAlmostEqual(year_fraction("ACT/360", s, e), 366 / 360)
        self.assertAlmostEqual(year_fraction("ACT/365F", s, e), 366 / 365)
        self.assertAlmostEqual(year_fraction("ACT/ACT ISDA", s, e), 1.0)

    def test_icma_regular_period_is_exactly_one_over_f(self):
        for f, (s, e) in ((2, (date(2024, 2, 29), date(2024, 8, 29))), (4, (date(2023, 12, 15), date(2024, 3, 15)))):
            self.assertAlmostEqual(year_fraction("ACT/ACT ICMA", s, e, f, (e - s).days), 1 / f, places=14)

    def test_errors(self):
        with self.assertRaises(ValueError):
            year_fraction("NOPE", date(2020, 1, 1), date(2021, 1, 1))
        with self.assertRaises(ValueError):
            year_fraction("ACT/360", date(2021, 1, 1), date(2020, 1, 1))


class Cal(unittest.TestCase):
    def test_adjustments(self):
        c = Calendar(frozenset({date(2025, 1, 1)}))
        sat = date(2025, 3, 29)
        self.assertEqual(c.adjust(sat, "following"), date(2025, 3, 31))
        self.assertEqual(c.adjust(sat, "preceding"), date(2025, 3, 28))
        self.assertEqual(c.adjust(sat, "modified_following"), date(2025, 3, 31))  # same month: unchanged
        eom = date(2025, 5, 31)  # Saturday; following would roll into June
        self.assertEqual(c.adjust(eom, "following"), date(2025, 6, 2))
        self.assertEqual(c.adjust(eom, "modified_following"), date(2025, 5, 30))
        self.assertEqual(c.adjust(sat, "none"), sat)
        self.assertEqual(c.adjust(date(2025, 1, 1), "following"), date(2025, 1, 2))
        self.assertEqual(c.add_business_days(date(2025, 3, 28), 1), date(2025, 3, 31))
        self.assertEqual(c.add_business_days(date(2025, 3, 31), -1), date(2025, 3, 28))


class Sched(unittest.TestCase):
    def test_eom_no_drift(self):
        s = build_schedule(date(2020, 8, 31), date(2023, 2, 28), 2, True)
        self.assertEqual(s.ends[-1], date(2023, 2, 28))
        self.assertEqual(s.ends[-2], date(2022, 8, 31))
        self.assertEqual(s.ends[-3], date(2022, 2, 28))

    def test_short_first_stub(self):
        s = build_schedule(date(2020, 3, 10), date(2022, 1, 15), 2)
        self.assertEqual(s.starts[0], date(2020, 3, 10))
        self.assertEqual(s.ends[0], date(2020, 7, 15))
        self.assertGreater(s.ref_days[0], (s.ends[0] - s.starts[0]).days)

    def test_contiguity_and_monotonic(self):
        s = build_schedule(date(2019, 5, 17), date(2041, 11, 30), 4)
        self.assertEqual(s.starts[1:], s.ends[:-1])
        self.assertTrue(all(a < b for a, b in zip(s.ends, s.ends[1:])))

    def test_add_months_leap(self):
        self.assertEqual(add_months(date(2024, 2, 29), 12, True), date(2025, 2, 28))
        self.assertEqual(add_months(date(2024, 1, 31), 1, False), date(2024, 2, 29))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            build_schedule(date(2020, 1, 1), date(2030, 1, 1), 5)
        with self.assertRaises(ValueError):
            build_schedule(date(2030, 1, 1), date(2020, 1, 1), 2)


if __name__ == "__main__":
    unittest.main()
