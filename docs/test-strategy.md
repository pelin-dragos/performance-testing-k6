# Performance test strategy

## What is at risk

Nobody has stated a service level for this application, so the risks are the ones a team would
ask about before a release:

1. **A change makes the API slower and nobody sees it** (the reason for the gate).
2. **Traffic grows and something runs out first**, and we do not know what (capacity).
3. **A spike or an outage of a neighbour degrades everything**, including requests that do not
   depend on it (resilience).
4. **Overload shows as waiting, not as errors**, so an error-rate alarm stays quiet.
5. **Results that look good because the test is wrong** (a cached read repeated, a failed request
   counted as fast, a load generator that is the bottleneck, a test environment that breaks).

## Load model

- **Open model** (arrival rate) for load, stress, spike and soak: new journeys arrive at a fixed
  rate whether or not the server keeps up, as real visitors do. Fixed virtual users only for the
  smoke test ([decision](adr/0003-open-load-model.md)).
- **A journey** is a short visit: browse and search, product detail, cart, sign-in, order. Four
  kinds, in the proportions below.
- **Traffic mix (assumption):** 80% browsing, 15% cart, 3% guest order, 2% signed-in order. There is
  no real traffic data; the mix is a guess, and the report says so.
- **"Normal" is 1200 journeys per minute** (about 127 requests per second, about 40% of the API's
  CPU limit). Also an assumption, chosen to leave room below the limit.
- **Data:** the seed (a small set) plus 50 test users; reset before every measured run.
- **Cache:** warm (the usual state of a running service). Product, brand and category reads are
  cached for an hour, so a test that repeats the same reads measures the cache. Inputs are varied.

## Targets and limits

Two different things, kept apart:

| What | Value | Where it comes from |
|---|---|---|
| Target for the report | read p95 under 500 ms, errors under 1%, no dropped iterations | **our assumption**, there is no business SLA |
| Regression limits | per endpoint: slowest p95 of 5 baseline runs plus the range between runs, at least 5 ms | measured ([baseline](../baseline/baseline.md)) |
| Failed writes | under 1% on their own | orders are under 1% of requests, so the total rate would hide a failing order |

A difference smaller than the measured run-to-run variation is reported as "no difference".

## Levels

| Level | Profile | Purpose | Run |
|---|---|---|---|
| Smoke | few users, every endpoint once | is the stack alive and answering correctly | every pull request |
| Short load | 300 journeys/min, 2 min | catch an obvious regression with a generous ceiling | every pull request |
| Baseline | 1200 journeys/min, 5 x 5 min | reference values and their variation | by hand, 30 min |
| Nightly | 600 journeys/min, 3 x 3 min | compare with the recorded CI baseline | nightly, warns first |
| Stress | steps up to 6000 journeys/min | find where it stops keeping up | by hand |
| Spike | 1200 to 6000 in 10 s, held 60 s | does it come back | by hand |
| Soak | 1200 journeys/min, 2 h | drift in time or memory | by hand |
| Experiments | one setting at a time, 3 runs each | evidence for the bottleneck | by hand, 75 min |

## What every measured run states

Machine, container limits, data volume, cache state, k6 version, load profile, number of runs.
A run is **invalid** (and discarded) when iterations were dropped by the generator, when another
container started during it, or when the generator's own CPU is saturated.

## Risks and the way each is covered

| Risk | Covered by |
|---|---|
| 1. Silent slowdown | pull request gate, nightly comparison, planting proof ([stage 6](stage-6-ci.md)) |
| 2. Unknown limit | stress run: API CPU is the limit; experiments confirm ([stage 4](stage-4-stress-spike-soak.md), [5](stage-5-experiments.md)) |
| 3. Degradation by a neighbour | soak that ran into a dead mail server: reads went from 7 ms to 2 s ([stage 4](stage-4-stress-spike-soak.md)) |
| 4. Waiting, not errors | latency and dropped-iteration thresholds next to the error rate |
| 5. A test that lies | cache state stated, varied inputs, content checks, windowed percentiles, failed writes checked alone |

## Out of scope, on purpose

Any host we do not own (including the public Toolshop demo); browser-side performance; registration
(it calls an external password-breach service); capacity claims about production; distributed load
and cloud load generation; changing Toolshop code; business-rule checks (project 1).
