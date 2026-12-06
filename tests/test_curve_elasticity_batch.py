import math
import random
import unittest
from datetime import date
from bondengine import Bond, ZeroCurve, price_from_curve, zspread_from_clean, fit_log_log, optimal_price
from bondengine.batch import Request, price_batch, price_one


class Curve(unittest.TestCase):
    C = ZeroCurve([0.5, 1, 2, 5, 10], [0.03, 0.035, 0.04, 0.045, 0.05])

    def test_pillars_exact_and_flat_extrapolation(self):
        for t, r in zip(self.C.t, self.C.r):
            self.assertEqual(self.C.zero(t), r)
        self.assertEqual(self.C.zero(0.01), 0.03)
        self.assertEqual(self.C.zero(50), 0.05)
        self.assertAlmostEqual(self.C.zero(1.5), 0.0375, places=15)

    def test_flat_curve_prices_zero_coupon_in_closed_form(self):
        flat = ZeroCurve([1, 10], [0.04, 0.04])
        b = Bond("z", date(2020, 1, 15), date(2030, 1, 15), 0.0, 2, "30/360", pay_adjust="none")
        s = date(2025, 1, 15)
        t = (date(2030, 1, 15) - s).days / 365
        self.assertAlmostEqual(price_from_curve(b, flat, s), 100 * math.exp(-0.04 * t), places=10)

    def test_zspread_roundtrip(self):
        b = Bond("c", date(2020, 3, 15), date(2032, 9, 15), 0.065, 2, "ACT/ACT ICMA")
        s = date(2026, 2, 10)
        for z in (-0.005, 0.0, 0.0123, 0.08):
            p = price_from_curve(b, self.C, s, z)
            self.assertAlmostEqual(zspread_from_clean(b, self.C, p, s), z, places=10)

    def test_bad_curves(self):
        for args in (([], []), ([1, 1], [0.1, 0.1]), ([1, 2], [0.1]), ([0, 1], [0.1, 0.1]),
                     ([1, 2], [0.1, float("nan")])):
            with self.assertRaises(ValueError):
                ZeroCurve(*args)


class Elasticity(unittest.TestCase):
    def test_recovers_known_elasticity_and_ci_coverage(self):
        rng = random.Random(2024)
        hits = 0
        trials = 300
        for _ in range(trials):
            ps = [rng.uniform(90, 110) for _ in range(120)]
            qs = [5e6 * (p / 100) ** -1.8 * math.exp(rng.gauss(0, 0.08)) for p in ps]
            f = fit_log_log(ps, qs)
            hits += f["ci95_low"] <= -1.8 <= f["ci95_high"]
        self.assertGreater(hits / trials, 0.90)   # nominal 95%
        self.assertLess(hits / trials, 0.99)

    def test_exact_power_law(self):
        ps = [1, 2, 3, 4, 5.5]
        f = fit_log_log(ps, [10 * p ** -2.5 for p in ps])
        self.assertAlmostEqual(f["elasticity"], -2.5, places=10)
        self.assertAlmostEqual(f["r2"], 1.0, places=10)

    def test_validation_and_optimal_price(self):
        with self.assertRaises(ValueError):
            fit_log_log([1, 1, 1], [1, 2, 3])
        with self.assertRaises(ValueError):
            fit_log_log([1, 2, -3], [1, 2, 3])
        with self.assertRaises(ValueError):
            fit_log_log([1, 2], [1, 2])
        self.assertAlmostEqual(optimal_price(-3.0, 10.0), 15.0)
        with self.assertRaises(ValueError):
            optimal_price(-0.5, 10.0)


class Batch(unittest.TestCase):
    def _reqs(self, n):
        rng = random.Random(3)
        out = []
        for i in range(n):
            b = Bond(f"b{i}", date(2018, 1, 1), date(2018, 1, 1).replace(year=2030 + i % 10), 0.05,
                     rng.choice([1, 2, 4]), "30/360")
            out.append(Request(b, date(2025, 6, 2), "yield_pct", rng.uniform(1, 12)))
        return out

    def test_parallel_equals_serial_bitwise_and_ordered(self):
        reqs = self._reqs(2500)
        c = ZeroCurve([1, 10], [0.03, 0.05])
        self.assertEqual(price_batch(reqs, c, 1), price_batch(reqs, c, 2))

    def test_order_independence(self):
        reqs = self._reqs(300)
        a = {r["id"]: r for r, _ in price_batch(reqs)}
        b = {r["id"]: r for r, _ in price_batch(list(reversed(reqs)))}
        self.assertEqual(a, b)

    def test_bad_rows_are_quarantined_not_fatal(self):
        good = self._reqs(1)[0]
        bad = Request(good.bond, date(2040, 1, 1), "yield_pct", 5.0)
        bad2 = Request(good.bond, good.settle, "clean_price", -5.0)
        bad3 = Request(good.bond, good.settle, "mystery", 5.0)
        res = price_batch([good, bad, bad2, bad3])
        self.assertIsNotNone(res[0][0])
        self.assertTrue(all(r is None and e for r, e in res[1:]))

    def test_all_quote_types_agree(self):
        b = Bond("q", date(2020, 1, 15), date(2031, 1, 15), 0.07, 2, "30/360")
        c = ZeroCurve([1, 10], [0.03, 0.05])
        s = date(2025, 9, 3)
        r1, _ = price_one(Request(b, s, "yield_pct", 6.5), c)
        r2, _ = price_one(Request(b, s, "clean_price", r1["clean"]), c)
        r3, _ = price_one(Request(b, s, "zspread_bps", r1["zspread_bps"]), c)
        for k in ("ytm_pct", "clean", "dv01", "zspread_bps"):
            self.assertAlmostEqual(r1[k], r2[k], places=7)
            self.assertAlmostEqual(r1[k], r3[k], places=7)


if __name__ == "__main__":
    unittest.main()
