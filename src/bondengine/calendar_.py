"""Business-day calendar and adjustment conventions."""
from datetime import date, timedelta
from typing import FrozenSet

CONVENTIONS = ("none", "following", "modified_following", "preceding")


class Calendar:
    """Weekend + explicit holiday set. Immutable and hashable."""

    def __init__(self, holidays: FrozenSet[date] = frozenset()):
        self.holidays = frozenset(holidays)

    def is_business_day(self, d: date) -> bool:
        return d.weekday() < 5 and d not in self.holidays

    def adjust(self, d: date, conv: str = "following") -> date:
        if conv == "none":
            return d
        if conv not in CONVENTIONS:
            raise ValueError(f"unknown business-day convention: {conv!r}")
        step = -1 if conv == "preceding" else 1
        x = d
        while not self.is_business_day(x):
            x += timedelta(days=step)
        if conv == "modified_following" and x.month != d.month:
            x = d
            while not self.is_business_day(x):
                x -= timedelta(days=1)
        return x

    def add_business_days(self, d: date, n: int) -> date:
        step = 1 if n >= 0 else -1
        x, left = d, abs(n)
        while left:
            x += timedelta(days=step)
            if self.is_business_day(x):
                left -= 1
        return x


WEEKENDS_ONLY = Calendar()
