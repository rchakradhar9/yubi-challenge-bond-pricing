"""CLI: `python -m bondengine run|bench|gen`."""
import argparse
import csv
import json
import os
import platform
import sys
import time

from .batch import price_batch
from .elasticity import fit_log_log
from .gen import generate
from .io_ import load_curve, load_demand, load_requests


def cmd_run(a):
    reqs, errs = load_requests(os.path.join(a.data, "sample_bonds.csv"))
    curve = load_curve(os.path.join(a.data, "curve.csv"))
    t0 = time.perf_counter()
    res = price_batch(reqs, curve, a.workers)
    dt = time.perf_counter() - t0
    rows = [r for r, e in res if r]
    errs += [e for r, e in res if e]
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "results.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(a.out, "errors.txt"), "w") as fh:
        fh.write("\n".join(errs) + "\n")
    p, q = load_demand(os.path.join(a.data, "demand_obs.csv"))
    fit = fit_log_log(p, q)
    summary = {"bonds_in": len(reqs) + len([e for e in errs if e.startswith("line")]),
               "priced": len(rows), "quarantined": len(errs),
               "throughput_bonds_per_sec": round(len(reqs) / dt),
               "demand_elasticity": {k: round(v, 4) for k, v in fit.items()},
               "lerner_margin_pct": round(-100.0 / fit["elasticity"], 2)
               if fit["elasticity"] < -1 else None}
    with open(os.path.join(a.out, "summary.json"), "w") as fh:
        json.dump(summary, fh, indent=2)
    print(json.dumps(summary, indent=2))
    print(f"wrote {a.out}/results.csv, summary.json, errors.txt")


def cmd_bench(a):
    from .bench import run_bench
    print(json.dumps(run_bench(a.data, a.workers), indent=2))


def cmd_gen(a):
    generate(a.data, a.n, a.seed)
    print(f"generated data in {a.data}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="bondengine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("run", cmd_run), ("bench", cmd_bench), ("gen", cmd_gen)):
        sp = sub.add_parser(name)
        sp.add_argument("--data", default="data")
        sp.add_argument("--out", default="out")
        sp.add_argument("--workers", type=int, default=1)
        sp.add_argument("--n", type=int, default=5000)
        sp.add_argument("--seed", type=int, default=7)
        sp.set_defaults(fn=fn)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
