# Problem 1 - High-Precision Bond Pricing Engine

**Candidate Name:** Rayavaram Chakradhar

**Institution & Roll Identifier:** VIT-AP University | 23BCE7654

**GitHub Repository Link:** https://github.com/rchakradhar9/yubi-challenge-bond-pricing

**Target Commit Hash:** eb6bf2d

## 1\. Problem Definition

Price fixed-rate and zero-coupon bonds deterministically and at high throughput from market data (quoted yield, clean price, or curve z-spread), honouring term-sheet conventions (day counts, frequency, stubs, month-end, business-day adjustment), and report risk plus price sensitivity: yield elasticity and demand elasticity.

## 2\. Solution Approach

User flow: load bonds, curve and demand observations -> validate (bad rows quarantined with reason) -> price in batch -> `results.csv`, `summary.json`.
Trade-offs: (a) stdlib only: zero dependency risk, slower than NumPy; (b) float64, not Decimal: faster, tolerance-tested at 1e-9; (c) bracketed Newton-bisection: guaranteed convergence over Newton-only speed; (d) street-convention yield, not curve-implied only.

## 3\. User Interface

CLI (`make run|test|bench`) with CSV in/out; no GUI, as the workload is batch.

## 4\. System Architecture \& Technical Approach

Dirty price P(y) = sum CF\_k (1+y/f)^-(w+k); accrued = C x yearfrac(start, settle); clean = P - accrued. Macaulay D = sum(t PV)/(f P); modified = D/(1+y/f); convexity = sum(t(t+1)PV)/(f^2 P (1+y/f)^2); DV01 = modified x P x 1e-4; yield elasticity = -modified x y.
Curve: P = sum CF exp(-(z(t)+s)t); z-spread s solved by the same solver.
Demand elasticity: log-log OLS `ln q = a + e ln p`, with SE and 95% CI; Lerner price p\* = c e/(1+e) for e < -1.
Choices: immutable hashable `Bond` plus LRU-cached schedules (schedule built once per bond), one `pow` per pricing then repeated multiplication, `bisect` for period lookup, `multiprocessing.Pool` with order-preserving map.

## 5\. Invariants, Concurrency \& Edge Conditions

Invariants (tested): par bond at y = coupon prices at 100; independent closed-form annuity parity (1e-9) across frequencies and coupons; price strictly decreasing in yield; price-yield-price round trip on 1,500 random bonds (1e-9); analytics match finite differences; serial and parallel results bit-identical and order-independent; pure functions, no shared mutable state.
Edge cases: settle on coupon date, day before maturity, at or after maturity, before issue, negative and 500% yields, 30y monthly bonds (overflow-safe bracket), zero coupon, leap-day and month-end schedules, NaN/negative price, invalid frequency/day count, malformed curves, unattainable prices, unknown quote types. Bad rows never crash a batch.

## 6\. Empirical Benchmarks

Environment: Python 3.12.3, Linux x86\_64, 1 vCPU sandbox, 5,000 seeded bonds (mixed day counts, frequencies 1-12, 0-30y), warm cache.

* Full pipeline (solve yield, analytics, z-spread): median **4.2k bonds/s**; per-bond latency p50 173 us, p99 1.8 ms.
* Yield-to-analytics hot path: median **105k bonds/s** (single core).
* Demand elasticity on 200 synthetic points, true e = -1.8: estimate -1.83, 95% CI covers truth; coverage over 300 simulated datasets within 90-99% (tested).
Reproduce: `make bench`.

## 7\. Trade-Offs \& Scalability

Python gives clarity and exact reproducibility but caps single-core speed. At 10x scale the bottlenecks are (1) the z-spread solve (about 6 curve evaluations, each with a bisect and exp per cash flow) and (2) cold schedule construction. Remediation: precompute discount factors on a fixed time grid, vectorise with NumPy or port the kernel to Rust/C++, share the schedule cache across workers, and shard by ISIN with a stateless worker fleet.
Not modelled: ex-coupon periods, callable/floating structures, exact odd-last-coupon conventions.

## 8\. AI Assistance Audit Log

Tools: Claude (Anthropic) for design, code and tests.
Flaw 1: the solver's lower yield bound was -0.999 x f, so 30y monthly bonds computed (1+y/f)^-360 and raised OverflowError (338 of 5,003 sample rows quarantined). Diagnosis: sample run's error file; fix: bound at -f/2 (base >= 0.5); 11 rows remain quarantined: 3 deliberately malformed plus 8 prices unattainable above -f/2 yield.
Flaw 2: generated tests had wrong expectations (simple instead of compound last-period interest; a miscounted 30/360 day count; a wrong modified-following case). Diagnosis: hand-recomputation against the ISDA definitions; the engine was right, the tests were fixed.

