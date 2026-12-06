"""Price elasticity of demand from observed (price, quantity) pairs: log-log OLS."""
import math
from typing import Dict, Sequence


def fit_log_log(prices: Sequence[float], quantities: Sequence[float]) -> Dict[str, float]:
    """ln q = a + e ln p.  Returns elasticity e with std-error, R^2 and 95% CI (normal approx)."""
    n = len(prices)
    if n != len(quantities) or n < 3:
        raise ValueError("need >= 3 paired observations")
    if any(p <= 0 or q <= 0 or not math.isfinite(p) or not math.isfinite(q)
           for p, q in zip(prices, quantities)):
        raise ValueError("prices and quantities must be positive and finite")
    x = [math.log(p) for p in prices]
    y = [math.log(q) for q in quantities]
    mx, my = math.fsum(x) / n, math.fsum(y) / n
    sxx = math.fsum((a - mx) ** 2 for a in x)
    if sxx == 0.0:
        raise ValueError("prices have zero variance; elasticity not identifiable")
    sxy = math.fsum((a - mx) * (b - my) for a, b in zip(x, y))
    e = sxy / sxx
    a0 = my - e * mx
    sse = math.fsum((b - (a0 + e * a)) ** 2 for a, b in zip(x, y))
    sst = math.fsum((b - my) ** 2 for b in y)
    se = math.sqrt(sse / (n - 2) / sxx)
    return {"elasticity": e, "intercept": a0, "std_err": se,
            "r2": 1.0 - sse / sst if sst else 1.0,
            "ci95_low": e - 1.96 * se, "ci95_high": e + 1.96 * se, "n": n}


def optimal_price(elasticity: float, unit_cost: float) -> float:
    """Lerner / constant-elasticity rule: p* = c * e / (1 + e). Needs e < -1 (elastic demand)."""
    if elasticity >= -1.0:
        raise ValueError("revenue/profit-maximising price undefined for inelastic demand (e >= -1)")
    if unit_cost <= 0:
        raise ValueError("unit cost must be positive")
    return unit_cost * elasticity / (1.0 + elasticity)
