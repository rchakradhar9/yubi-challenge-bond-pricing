"""CSV loaders with row-level validation: bad rows are quarantined, never crash the run."""
import csv
from datetime import date
from typing import List, Tuple

from .batch import Request, QUOTE_TYPES
from .bond import Bond
from .curve import ZeroCurve


def load_requests(path: str) -> Tuple[List[Request], List[str]]:
    reqs, errs = [], []
    with open(path, newline="") as fh:
        for n, row in enumerate(csv.DictReader(fh), start=2):
            try:
                if row["quote_type"] not in QUOTE_TYPES:
                    raise ValueError(f"unknown quote_type {row['quote_type']!r}")
                bond = Bond(id=row["id"], issue=date.fromisoformat(row["issue"]),
                            maturity=date.fromisoformat(row["maturity"]),
                            coupon=float(row["coupon_pct"]) / 100.0, freq=int(row["freq"]),
                            daycount=row["daycount"])
                reqs.append(Request(bond, date.fromisoformat(row["settle"]),
                                    row["quote_type"], float(row["quote"])))
            except (ValueError, KeyError, TypeError) as exc:
                errs.append(f"line {n}: {exc}")
    return reqs, errs


def load_curve(path: str) -> ZeroCurve:
    t, r = [], []
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            t.append(float(row["tenor_years"]))
            r.append(float(row["zero_rate_pct"]) / 100.0)
    return ZeroCurve(t, r)


def load_demand(path: str):
    p, q = [], []
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            p.append(float(row["price"]))
            q.append(float(row["quantity"]))
    return p, q
