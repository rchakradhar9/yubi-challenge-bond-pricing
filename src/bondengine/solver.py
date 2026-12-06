"""Safeguarded Newton-bisection root finder (bracketed, so it can never diverge)."""
from typing import Callable, Tuple


def solve_decreasing(fn: Callable[[float], Tuple[float, float]], lo: float, hi: float,
                     guess: float, tol: float = 1e-13, max_iter: int = 200,
                     expand_hi: bool = True) -> float:
    """Root of a strictly DECREASING function. fn(x) -> (value, derivative).

    Requires fn(lo) > 0. hi is expanded geometrically until fn(hi) < 0.
    """
    flo, _ = fn(lo)
    if flo < 0:
        raise ValueError("target above maximum attainable value in search range")
    fhi, _ = fn(hi)
    n = 0
    while fhi > 0:
        if not expand_hi or n > 12:
            raise ValueError("target below minimum attainable value in search range")
        hi = hi * 2 + 1.0
        fhi, _ = fn(hi)
        n += 1
    x = min(max(guess, lo), hi)
    for _ in range(max_iter):
        fx, dfx = fn(x)
        if abs(fx) < tol:
            return x
        if fx > 0:
            lo = x
        else:
            hi = x
        if dfx != 0.0:
            nx = x - fx / dfx
        else:
            nx = lo - 1.0
        if not (lo < nx < hi):
            nx = 0.5 * (lo + hi)
        if abs(nx - x) < 1e-16:
            return nx
        x = nx
    return x
