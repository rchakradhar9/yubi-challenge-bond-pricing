"""Core invariants: parity with an independent closed form, round-trips, monotonicity,
finite-difference agreement of analytics, determinism."""
import random
import unittest
from datetime import date, timedelta
from bondengine import (Bond, analytics_from_yield, analytics_from_clean, clean_from_yield,
                        yield_from_clean, accrued_interest)
from bondengine.daycount import CONVENTIONS


def closed_form_clean(c, y, n, f):
    """Independent formula: bond priced ON a coupon date with n remaining coupons (per 100)."""
    i = y / f
    cp = 100 * c / f
    if i == 0:
        return cp * n + 100
    return cp * (1 - (1 + i) ** -n) / i + 100 * (1 + i) ** -n


class Parity(unittest.TestCase):
    def test_closed_form_parity_on_coupon_dates(self):
        for f in (1, 2, 4, 12):
            for c in (0.0, 0.03, 0.07, 0.15):
                for y in (-0.01, 0.0, 0.02, 0.0725, 0.30):
                    n = 7 * f
                    mat = date(2032, 6, 15)
                    issue = date(2025, 6, 15)
                    b = Bond("p", issue, mat, c, f, "30/360")
                    got = clean_from_yield(b, y, issue)
                    self.assertAlmostEqual(got, closed_form_clean(c, y, n, f), places=9, msg=(f, c, y))

    def test_par_bond_prices_at_par(self):
        for f in (1, 2, 4):
            b = Bond("par", date(2020, 1, 15), date(2035, 1, 15), 0.05, f, "30/360")
            self.assertAlmostEqual(clean_from_yield(b, 0.05, date(2026, 1, 15)), 100.0, places=10)

    def test_zero_coupon_exact(self):
        b = Bond("z", date(2020, 1, 15), date(2030, 1, 15), 0.0, 2, "ACT/ACT ICMA")
        s = date(2025, 1, 15)
        self.assertAlmostEqual(clean_from_yield(b, 0.06, s), 100 / 1.03 ** 10, places=10)
        self.assertEqual(accrued_interest(b, s), 0.0)

    def test_accrued_midperiod_30_360(self):
        b = Bond("a", date(2020, 1, 15), date(2030, 1, 15), 0.06, 2, "30/360")
        self.assertAlmostEqual(accrued_interest(b, date(2025, 4, 15)), 1.5, places=12)  # 90/360*6
        self.assertAlmostEqual(accrued_interest(b, date(2025, 1, 15)), 0.0, places=12)


def random_bond(rng, i):
    issue = date(2010, 1, 1) + timedelta(days=rng.randint(0, 5000))
    mat = issue + timedelta(days=rng.randint(400, 365 * 30))
    b = Bond(f"r{i}", issue, mat, rng.choice([0.0, rng.uniform(0.005, 0.12)]),
             rng.choice([1, 2, 4, 12]), rng.choice(CONVENTIONS))
    lo = max(issue, date(2010, 1, 2))
    span = (mat - lo).days - 2
    return b, lo + timedelta(days=rng.randint(0, span))


class Fuzz(unittest.TestCase):
    def test_roundtrip_price_yield_price(self):
        rng = random.Random(1234)
        for i in range(1500):
            b, s = random_bond(rng, i)
            y = rng.uniform(-0.02, 0.25)
            p = clean_from_yield(b, y, s)
            y2 = yield_from_clean(b, p, s)
            self.assertAlmostEqual(y, y2, places=9, msg=(b, s, y))
            self.assertAlmostEqual(clean_from_yield(b, y2, s), p, places=9)

    def test_price_strictly_decreasing_in_yield(self):
        rng = random.Random(99)
        for i in range(300):
            b, s = random_bond(rng, i)
            ys = [-0.02 + 0.01 * k for k in range(30)]
            ps = [clean_from_yield(b, y, s) for y in ys]
            self.assertTrue(all(a > c for a, c in zip(ps, ps[1:])), b)

    def test_analytics_match_finite_differences(self):
        rng = random.Random(5)
        h = 1e-5
        for i in range(200):
            b, s = random_bond(rng, i)
            y = rng.uniform(0.01, 0.15)
            a = analytics_from_yield(b, y, s)
            pu = clean_from_yield(b, y + h, s) + accrued_interest(b, s)
            pd = clean_from_yield(b, y - h, s) + accrued_interest(b, s)
            p0 = a.dirty
            self.assertAlmostEqual(a.modified, -(pu - pd) / (2 * h) / p0, delta=1e-5 * max(1, a.modified))
            self.assertAlmostEqual(a.convexity, (pu + pd - 2 * p0) / h ** 2 / p0, delta=1e-3 * max(1, a.convexity))
            self.assertAlmostEqual(a.dv01, -(pu - pd) / (2 * h) * 1e-4, delta=1e-6)
            self.assertAlmostEqual(a.yield_elasticity, -a.modified * y, places=12)
            self.assertGreater(a.macaulay, 0)
            self.assertLessEqual(a.modified, a.macaulay + 1e-12 if y >= 0 else 1e9)

    def test_deterministic_bitwise(self):
        rng = random.Random(77)
        for i in range(200):
            b, s = random_bond(rng, i)
            self.assertEqual(analytics_from_yield(b, 0.0613, s), analytics_from_yield(b, 0.0613, s))


class Edges(unittest.TestCase):
    B = Bond("e", date(2020, 1, 15), date(2030, 1, 15), 0.06, 2, "30/360")

    def test_settle_on_coupon_date_has_zero_accrued(self):
        self.assertEqual(accrued_interest(self.B, date(2027, 7, 15)), 0.0)

    def test_last_day_before_maturity(self):
        a = analytics_from_yield(self.B, 0.06, date(2030, 1, 14))
        self.assertAlmostEqual(a.dirty, 103.0 / 1.03 ** (1 / 180), places=9)  # ICMA compounds the stub

    def test_rejects_bad_settlement(self):
        with self.assertRaises(ValueError):
            clean_from_yield(self.B, 0.05, date(2030, 1, 15))
        with self.assertRaises(ValueError):
            clean_from_yield(self.B, 0.05, date(2019, 12, 31))

    def test_rejects_invalid_inputs(self):
        with self.assertRaises(ValueError):
            clean_from_yield(self.B, -2.5, date(2025, 1, 15))      # y <= -f
        with self.assertRaises(ValueError):
            yield_from_clean(self.B, -1.0, date(2025, 1, 15))
        with self.assertRaises(ValueError):
            yield_from_clean(self.B, float("nan"), date(2025, 1, 15))
        with self.assertRaises(ValueError):
            yield_from_clean(self.B, 1e9, date(2025, 1, 15))       # unattainable price
        with self.assertRaises(ValueError):
            Bond("x", date(2020, 1, 1), date(2030, 1, 1), 0.05, 3 + 2, "30/360")
        with self.assertRaises(ValueError):
            Bond("x", date(2020, 1, 1), date(2030, 1, 1), float("nan"), 2, "30/360")

    def test_extreme_yields_and_long_monthly(self):
        b = Bond("m", date(2000, 1, 31), date(2055, 1, 31), 0.09, 12, "ACT/360")
        s = date(2026, 3, 3)
        for y in (-0.5, 0.0, 1.0, 5.0):
            p = clean_from_yield(b, y, s)
            self.assertTrue(p > 0 and p == p)
            self.assertAlmostEqual(yield_from_clean(b, p, s), y, places=7)

    def test_negative_yield_gives_premium_over_undiscounted_sum(self):
        z = Bond("n", date(2020, 1, 15), date(2030, 1, 15), 0.0, 1, "30/360")
        self.assertGreater(clean_from_yield(z, -0.01, date(2025, 1, 15)), 100.0)


if __name__ == "__main__":
    unittest.main()
