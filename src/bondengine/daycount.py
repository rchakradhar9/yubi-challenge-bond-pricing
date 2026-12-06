"""Day-count conventions. All functions are pure and deterministic."""
from datetime import date

CONVENTIONS = ("30/360", "30E/360", "ACT/360", "ACT/365F", "ACT/ACT ISDA", "ACT/ACT ICMA")


def _is_leap(y: int) -> bool:
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def days_30_360(d1: date, d2: date, european: bool = False) -> int:
    """30/360 Bond Basis (ISDA 2006) or 30E/360 (european=True)."""
    a, b = d1.day, d2.day
    if european:
        a, b = min(a, 30), min(b, 30)
    else:
        if a == 31:
            a = 30
        if b == 31 and a == 30:
            b = 30
    return 360 * (d2.year - d1.year) + 30 * (d2.month - d1.month) + (b - a)


def day_count(conv: str, s: date, e: date) -> int:
    """Numerator used for fraction-of-period calculations."""
    if conv == "30/360":
        return days_30_360(s, e)
    if conv == "30E/360":
        return days_30_360(s, e, True)
    if conv in CONVENTIONS:
        return (e - s).days
    raise ValueError(f"unknown day count convention: {conv!r}")


def year_fraction(conv: str, s: date, e: date, freq: int = 2, ref_days: int = 0) -> float:
    """Accrual year fraction between s and e (s <= e).

    ref_days: actual days in the (notional) regular coupon period; only used by ACT/ACT ICMA.
    """
    if e < s:
        raise ValueError("end date precedes start date")
    if conv == "30/360":
        return days_30_360(s, e) / 360.0
    if conv == "30E/360":
        return days_30_360(s, e, True) / 360.0
    if conv == "ACT/360":
        return (e - s).days / 360.0
    if conv == "ACT/365F":
        return (e - s).days / 365.0
    if conv == "ACT/ACT ISDA":
        if s.year == e.year:
            return (e - s).days / (366.0 if _is_leap(s.year) else 365.0)
        d1 = (date(s.year + 1, 1, 1) - s).days / (366.0 if _is_leap(s.year) else 365.0)
        d2 = (e - date(e.year, 1, 1)).days / (366.0 if _is_leap(e.year) else 365.0)
        return d1 + (e.year - s.year - 1) + d2
    if conv == "ACT/ACT ICMA":
        if ref_days <= 0:
            raise ValueError("ACT/ACT ICMA requires ref_days > 0")
        return (e - s).days / (freq * ref_days)
    raise ValueError(f"unknown day count convention: {conv!r}")
