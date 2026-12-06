"""Deterministic synthetic market-data generator (seeded). Used for sample + stress data."""
import csv
import math
import os
import random
from datetime import date, timedelta

from .daycount import CONVENTIONS


def generate(out_dir: str, n_bonds: int = 5000, seed: int = 7, anchor: date = date(2025, 6, 2)):
    os.makedirs(out_dir, exist_ok=True)
    rng = random.Random(seed)
    with open(os.path.join(out_dir, "sample_bonds.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "issue", "maturity", "coupon_pct", "freq", "daycount",
                    "settle", "quote_type", "quote"])
        for i in range(n_bonds):
            issue = anchor - timedelta(days=rng.randint(30, 3000))
            life = rng.randint(400, 365 * 30)
            mat = issue + timedelta(days=life)
            if mat <= anchor + timedelta(days=5):
                mat = anchor + timedelta(days=rng.randint(30, 3650))
            freq = rng.choice([1, 2, 2, 2, 4, 12])
            dc = rng.choice(CONVENTIONS)
            cpn = 0.0 if rng.random() < 0.05 else round(rng.uniform(1.0, 12.0), 3)
            qt = rng.choice(["yield_pct", "clean_price", "zspread_bps"])
            q = {"yield_pct": round(rng.uniform(1.0, 14.0), 3),
                 "clean_price": round(rng.uniform(55.0, 135.0), 3),
                 "zspread_bps": round(rng.uniform(-50, 600), 1)}[qt]
            w.writerow([f"B{i:05d}", issue, mat, cpn, freq, dc,
                        anchor + timedelta(days=rng.randint(0, 3)), qt, q])
        # deliberately malformed rows to exercise quarantine
        w.writerow(["BAD1", "2020-01-01", "2019-01-01", 5, 2, "30/360", anchor, "yield_pct", 5])
        w.writerow(["BAD2", "2020-01-01", "2030-01-01", 5, 5, "30/360", anchor, "yield_pct", 5])
        w.writerow(["BAD3", "2020-01-01", "2030-01-01", 5, 2, "BOGUS", anchor, "yield_pct", 5])
    with open(os.path.join(out_dir, "curve.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["tenor_years", "zero_rate_pct"])
        for t in (0.25, 0.5, 1, 2, 3, 5, 7, 10, 20, 30):
            w.writerow([t, round(3.5 + 1.2 * (1 - math.exp(-t / 4)), 4)])
    with open(os.path.join(out_dir, "demand_obs.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["price", "quantity"])
        drng = random.Random(seed + 1)
        for _ in range(200):  # true elasticity -1.8, multiplicative log-normal noise
            p = drng.uniform(90, 110)
            w.writerow([round(p, 4), round(5e6 * (p / 100) ** -1.8 * math.exp(drng.gauss(0, 0.08)), 2)])
