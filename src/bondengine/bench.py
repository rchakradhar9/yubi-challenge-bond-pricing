"""Latency / throughput benchmark with explicit environment disclosure."""
import os
import platform
import statistics
import sys
import time

from .batch import price_batch, price_one
from .io_ import load_curve, load_requests


def _pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p / 100 * len(xs)))]


def run_bench(data: str, workers: int = 1, repeats: int = 5):
    reqs, _ = load_requests(os.path.join(data, "sample_bonds.csv"))
    curve = load_curve(os.path.join(data, "curve.csv"))
    price_batch(reqs, curve, 1)  # warm schedule cache
    lat = []
    for r in reqs[:3000]:
        t = time.perf_counter()
        price_one(r, curve)
        lat.append((time.perf_counter() - t) * 1e6)
    runs = []
    for _ in range(repeats):
        t = time.perf_counter()
        price_batch(reqs, curve, 1)
        runs.append(len(reqs) / (time.perf_counter() - t))
    out = {"env": {"python": platform.python_version(), "platform": platform.platform(),
                   "cpus": os.cpu_count(), "n_bonds": len(reqs), "workers_serial": 1},
           "latency_us": {"p50": round(_pct(lat, 50), 1), "p95": round(_pct(lat, 95), 1),
                          "p99": round(_pct(lat, 99), 1)},
           "throughput_bonds_per_sec_serial": {"median": round(statistics.median(runs)),
                                               "min": round(min(runs)), "max": round(max(runs))}}
    # hot path: yield -> full analytics only (no solver, no curve)
    fast = [r for r in reqs if r.quote_type == "yield_pct"]
    from .bond import analytics_from_yield
    for r in fast:
        analytics_from_yield(r.bond, r.quote / 100.0, r.settle)
    fruns = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        for r in fast:
            analytics_from_yield(r.bond, r.quote / 100.0, r.settle)
        fruns.append(len(fast) / (time.perf_counter() - t0))
    out["throughput_yield_to_price_only"] = {"n": len(fast), "median": round(statistics.median(fruns))}
    if workers > 1:
        big = reqs * 8
        t = time.perf_counter()
        price_batch(big, curve, workers)
        out["throughput_bonds_per_sec_parallel"] = {"workers": workers,
                                                    "value": round(len(big) / (time.perf_counter() - t))}
    return out
