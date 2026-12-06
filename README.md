# Yubi Challenge - Problem 1: High-Precision Bond Pricing Engine

Deterministic, dependency-free (Python 3.12 stdlib only) bond pricing: term-sheet conventions,
day counts, schedules, yield/price/z-spread solvers, risk analytics and price elasticity.

## Run (one command, ~5 s)
```bash
make run
# or, containerised
docker build -t yubi-bond . && docker run --rm yubi-bond
```
Other targets: `make test` (36 tests), `make bench`, `make gen` (regenerate seeded sample data).

## Execution flow
`data/sample_bonds.csv` + `curve.csv` + `demand_obs.csv`
-> `io_` (row-level validation, bad rows quarantined)
-> `batch.price_batch` (order-preserving, optional process pool, bit-identical to serial)
-> `bond` (schedule -> accrued -> yield<->price) / `curve` (z-spread) / `elasticity`
-> `out/results.csv`, `out/summary.json`, `out/errors.txt`

## Layout
```
src/bondengine/  daycount.py  calendar_.py  schedule.py  bond.py  solver.py
                 curve.py  elasticity.py  batch.py  io_.py  gen.py  bench.py  cli.py
tests/           day counts, schedules, parity, fuzz round-trips, curve, elasticity, batch
data/            seeded sample inputs (incl. 3 deliberately malformed rows)
```

## Conventions (documented, deliberate)
* Prices per 100 face; yield = nominal annual, compounded `freq` times/year (street/ICMA).
* `dirty = sum CF_k (1+y/f)^-(w+k)`, `w = 1 - elapsed fraction of current period`.
* Day counts: 30/360 (Bond Basis), 30E/360, ACT/360, ACT/365F, ACT/ACT ISDA, ACT/ACT ICMA.
* Schedules generated backward from maturity, short first stub, end-of-month rule, no date drift.
* Curve: continuously compounded zero rates, linear in rate, flat extrapolation, ACT/365F time.
* No ex-coupon period; stub exponent uses the stub's own day count (simplification).
