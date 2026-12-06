"""Fixed-rate / zero-coupon bond pricing under street (ICMA/ISMA) yield conventions.

Prices are per 100 face. Yields are annual nominal rates compounded `freq` times per year.
dirty = sum_k CF_k * (1 + y/f) ** -(w + k),  w = 1 - elapsed fraction of the current period.
"""
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
import math

from .calendar_ import Calendar, WEEKENDS_ONLY
from .daycount import CONVENTIONS, day_count, year_fraction
from .schedule import Schedule, build_schedule, VALID_FREQ
from .solver import solve_decreasing


@dataclass(frozen=True)
class Bond:
    id: str
    issue: date
    maturity: date
    coupon: float            # annual rate as decimal (0.07 = 7%); 0.0 => zero-coupon
    freq: int = 2
    daycount: str = "30/360"
    redemption: float = 100.0
    eom: bool = True
    pay_adjust: str = "following"   # applies to payment dates used for curve discounting

    def __post_init__(self):
        if self.freq not in VALID_FREQ:
            raise ValueError(f"{self.id}: bad frequency {self.freq}")
        if self.daycount not in CONVENTIONS:
            raise ValueError(f"{self.id}: unknown day count {self.daycount!r}")
        if not (math.isfinite(self.coupon) and -0.5 < self.coupon < 1.0):
            raise ValueError(f"{self.id}: coupon out of range")
        if not (math.isfinite(self.redemption) and self.redemption > 0):
            raise ValueError(f"{self.id}: redemption must be > 0")
        if self.maturity <= self.issue:
            raise ValueError(f"{self.id}: maturity must be after issue")


@dataclass(frozen=True)
class _Flows:
    sched: Schedule
    coupons: tuple      # coupon amount per period, per 100 face
    pay_dates: tuple    # business-day adjusted payment dates


@lru_cache(maxsize=65536)
def _flows(bond: Bond, cal: Calendar = WEEKENDS_ONLY) -> _Flows:
    sc = build_schedule(bond.issue, bond.maturity, bond.freq, bond.eom)
    cps = tuple(100.0 * bond.coupon * year_fraction(bond.daycount, s, e, bond.freq, r)
                for s, e, r in zip(sc.starts, sc.ends, sc.ref_days))
    pay = tuple(cal.adjust(e, bond.pay_adjust) for e in sc.ends)
    return _Flows(sc, cps, pay)


def _locate(bond: Bond, settle: date, fl: _Flows) -> int:
    if settle < bond.issue:
        raise ValueError(f"{bond.id}: settlement {settle} before issue {bond.issue}")
    i = bisect_right(fl.sched.ends, settle)
    if i >= len(fl.sched.ends):
        raise ValueError(f"{bond.id}: settlement {settle} on/after maturity {bond.maturity}")
    return i


def accrued_interest(bond: Bond, settle: date) -> float:
    fl = _flows(bond)
    i = _locate(bond, settle, fl)
    s, r = fl.sched.starts[i], fl.sched.ref_days[i]
    return 100.0 * bond.coupon * year_fraction(bond.daycount, s, settle, bond.freq, r)


def _pv_terms(bond: Bond, y: float, settle: date):
    """Returns (dirty, sum pv*t, sum pv*t*(t+1)) with t in coupon periods."""
    f = bond.freq
    base = 1.0 + y / f
    if base <= 0.0:
        raise ValueError("yield must exceed -frequency")
    fl = _flows(bond)
    i = _locate(bond, settle, fl)
    s, e = fl.sched.starts[i], fl.sched.ends[i]
    elapsed = day_count(bond.daycount, s, settle) / day_count(bond.daycount, s, e)
    w = 1.0 - elapsed
    v = 1.0 / base
    n = len(fl.coupons)
    P = D1 = D2 = 0.0
    df = v ** w          # one pow per call; the rest is repeated multiplication
    t = w
    last = n - 1
    cps = fl.coupons
    for idx in range(i, n):
        cf = cps[idx] + bond.redemption if idx == last else cps[idx]
        pv = cf * df
        P += pv
        D1 += pv * t
        D2 += pv * t * (t + 1.0)
        df *= v
        t += 1.0
    return P, D1, D2


def dirty_from_yield(bond: Bond, y: float, settle: date) -> float:
    return _pv_terms(bond, y, settle)[0]


def clean_from_yield(bond: Bond, y: float, settle: date) -> float:
    return dirty_from_yield(bond, y, settle) - accrued_interest(bond, settle)


def yield_from_clean(bond: Bond, clean: float, settle: date) -> float:
    if not (math.isfinite(clean) and clean > 0):
        raise ValueError(f"{bond.id}: clean price must be positive and finite")
    target = clean + accrued_interest(bond, settle)
    f = bond.freq

    def fn(y):
        P, D1, _ = _pv_terms(bond, y, settle)
        return P - target, -D1 / (f * (1.0 + y / f))

    return solve_decreasing(fn, lo=-f * 0.5, hi=1.0, guess=max(bond.coupon, 0.01))


@dataclass(frozen=True)
class Analytics:
    id: str
    settle: date
    ytm: float
    clean: float
    dirty: float
    accrued: float
    macaulay: float       # years
    modified: float       # years
    convexity: float      # years^2
    dv01: float           # price change per 1bp, per 100 face
    yield_elasticity: float  # (dP/P)/(dy/y) = -ModDur * y


def analytics_from_yield(bond: Bond, y: float, settle: date) -> Analytics:
    P, D1, D2 = _pv_terms(bond, y, settle)
    f = bond.freq
    base = 1.0 + y / f
    mac = D1 / (f * P)
    mod = mac / base
    conv = D2 / (f * f * P * base * base)
    acc = accrued_interest(bond, settle)
    return Analytics(bond.id, settle, y, P - acc, P, acc, mac, mod, conv,
                     mod * P * 1e-4, -mod * y)


def analytics_from_clean(bond: Bond, clean: float, settle: date) -> Analytics:
    return analytics_from_yield(bond, yield_from_clean(bond, clean, settle), settle)
