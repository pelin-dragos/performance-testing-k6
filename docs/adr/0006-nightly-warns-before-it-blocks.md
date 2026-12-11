# 0006. The nightly comparison warns before it blocks

**Context.** Shared CI runners are noisy. A gate that fails for reasons nobody can explain gets
ignored, and then it protects nothing.

**Decision.** Pull requests are gated by a coarse check: failed requests, failed orders, dropped
iterations and a read p95 above a generous 500 ms, at a quarter of the baseline load. The fine
comparison with the recorded baseline runs nightly (3 runs of 3 minutes) and only reports a
difference, until the repository variable `PERF_GATE_BLOCKING` is `true`. The baseline for CI was
measured on a GitHub runner, not on a laptop. The coarse gate was proven by planting a 600 ms delay;
the nightly comparison was not.

**Consequences.** Nobody is blocked by runner noise, and a large regression still stops a merge.
The price: a small regression is only visible in the nightly report, and turning on blocking is
a decision for after weeks of nightly data, not a switch to flip today.
