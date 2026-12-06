"""Batch pricing. Each record is independent and priced by the same pure function, so
serial and multi-process results are bit-identical and order-preserving."""
from dataclasses import dataclass
from datetime import date
from multiprocessing import Pool
from typing import List, Optional, Sequence, Tuple

from .bond import Bond, analytics_from_yield, analytics_from_clean, clean_from_yield
from .curve import ZeroCurve, price_from_curve, zspread_from_clean

QUOTE_TYPES = ("yield_pct", "clean_price", "zspread_bps")


@dataclass(frozen=True)
class Request:
    bond: Bond
    settle: date
    quote_type: str
    quote: float


_CURVE: Optional[ZeroCurve] = None


def _init(curve):
    global _CURVE
    _CURVE = curve


def price_one(req: Request, curve: Optional[ZeroCurve] = None) -> Tuple[Optional[dict], Optional[str]]:
    """Returns (row, None) or (None, error message). Never raises on bad input."""
    curve = curve or _CURVE
    try:
        b, s = req.bond, req.settle
        if req.quote_type == "yield_pct":
            a = analytics_from_yield(b, req.quote / 100.0, s)
        elif req.quote_type == "clean_price":
            a = analytics_from_clean(b, req.quote, s)
        elif req.quote_type == "zspread_bps":
            if curve is None:
                raise ValueError("zspread quote requires a curve")
            clean = price_from_curve(b, curve, s, req.quote / 1e4)
            a = analytics_from_clean(b, clean, s)
        else:
            raise ValueError(f"unknown quote_type {req.quote_type!r}")
        z = None
        if curve is not None:
            z = zspread_from_clean(b, curve, a.clean, s) * 1e4
        return {"id": a.id, "settle": s.isoformat(), "ytm_pct": a.ytm * 100.0, "clean": a.clean,
                "dirty": a.dirty, "accrued": a.accrued, "macaulay": a.macaulay,
                "modified": a.modified, "convexity": a.convexity, "dv01": a.dv01,
                "yield_elasticity": a.yield_elasticity, "zspread_bps": z}, None
    except (ValueError, ArithmeticError, OverflowError) as exc:
        return None, f"{req.bond.id}: {exc}"


def price_batch(reqs: Sequence[Request], curve: Optional[ZeroCurve] = None, workers: int = 1):
    """Order-preserving. workers>1 uses a process pool."""
    if workers <= 1 or len(reqs) < 2000:
        return [price_one(r, curve) for r in reqs]
    chunk = max(64, len(reqs) // (workers * 8))
    with Pool(workers, initializer=_init, initargs=(curve,)) as pool:
        return pool.map(price_one, reqs, chunksize=chunk)
