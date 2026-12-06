"""Backward coupon-schedule generation with short-first-stub and EOM handling."""
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from typing import Tuple

VALID_FREQ = (1, 2, 3, 4, 6, 12)


def add_months(anchor: date, n: int, eom: bool = True) -> date:
    """Shift anchor by n months from the ANCHOR (never iteratively -> no day drift)."""
    total = anchor.year * 12 + (anchor.month - 1) + n
    y, m = divmod(total, 12)
    m += 1
    last = monthrange(y, m)[1]
    anchor_last = monthrange(anchor.year, anchor.month)[1]
    day = last if (eom and anchor.day == anchor_last) else min(anchor.day, last)
    return date(y, m, day)


@dataclass(frozen=True)
class Schedule:
    starts: Tuple[date, ...]
    ends: Tuple[date, ...]
    ref_days: Tuple[int, ...]  # actual days of the notional regular period (ICMA)


def build_schedule(issue: date, maturity: date, freq: int, eom: bool = True) -> Schedule:
    if freq not in VALID_FREQ:
        raise ValueError(f"frequency must be one of {VALID_FREQ}, got {freq}")
    if maturity <= issue:
        raise ValueError("maturity must be after issue")
    step = 12 // freq
    ends = [maturity]
    k = 1
    while True:
        d = add_months(maturity, -k * step, eom)
        if d <= issue:
            break
        ends.append(d)
        k += 1
    ends.reverse()
    starts = [issue] + ends[:-1]
    refs = []
    for idx, (s, e) in enumerate(zip(starts, ends)):
        if idx == 0 and s != add_months(e, -step, eom):
            refs.append((e - add_months(e, -step, eom)).days)  # short first stub: notional full period
        else:
            refs.append((e - s).days)  # regular period is its own reference
    return Schedule(tuple(starts), tuple(ends), tuple(refs))
