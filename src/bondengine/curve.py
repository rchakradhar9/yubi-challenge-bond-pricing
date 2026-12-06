"""Zero curve (continuous compounding, linear-in-rate interpolation) and spread pricing."""
from bisect import bisect_left
from datetime import date
import math
from typing import Sequence

from .bond import Bond, _flows, _locate, accrued_interest
from .solver import solve_decreasing


class ZeroCurve:
    def __init__(self, tenors: Sequence[float], rates: Sequence[float]):
        if len(tenors) != len(rates) or len(tenors) == 0:
            raise ValueError("curve needs equal-length, non-empty tenors and rates")
        if any(not math.isfinite(x) for x in list(tenors) + list(rates)):
            raise ValueError("curve contains non-finite values")
        if any(b <= a for a, b in zip(tenors, tenors[1:])) or tenors[0] <= 0:
            raise ValueError("tenors must be positive and strictly increasing")
        self.t = tuple(float(x) for x in tenors)
        self.r = tuple(float(x) for x in rates)

    def zero(self, t: float) -> float:
        if t <= self.t[0]:
            return self.r[0]
        if t >= self.t[-1]:
            return self.r[-1]
        j = bisect_left(self.t, t)
        t0, t1, r0, r1 = self.t[j - 1], self.t[j], self.r[j - 1], self.r[j]
        return r0 + (r1 - r0) * (t - t0) / (t1 - t0)

    def discount(self, t: float, spread: float = 0.0) -> float:
        return math.exp(-(self.zero(t) + spread) * t)


def _curve_pv(bond: Bond, curve: ZeroCurve, settle: date, spread: float):
    fl = _flows(bond)
    i = _locate(bond, settle, fl)
    n = len(fl.coupons)
    P = D = 0.0
    for idx in range(i, n):
        cf = fl.coupons[idx] + (bond.redemption if idx == n - 1 else 0.0)
        t = max((fl.pay_dates[idx] - settle).days, 0) / 365.0
        pv = cf * curve.discount(t, spread)
        P += pv
        D += t * pv
    return P, D


def price_from_curve(bond: Bond, curve: ZeroCurve, settle: date, spread: float = 0.0) -> float:
    """Clean price given a z-spread (decimal, continuous)."""
    return _curve_pv(bond, curve, settle, spread)[0] - accrued_interest(bond, settle)


def zspread_from_clean(bond: Bond, curve: ZeroCurve, clean: float, settle: date) -> float:
    target = clean + accrued_interest(bond, settle)

    def fn(s):
        P, D = _curve_pv(bond, curve, settle, s)
        return P - target, -D

    return solve_decreasing(fn, lo=-0.5, hi=1.0, guess=0.0)
