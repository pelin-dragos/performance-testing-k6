# performance-testing-k6

[![CI](https://github.com/pelin-dragos/performance-testing-k6/actions/workflows/ci.yml/badge.svg)](https://github.com/pelin-dragos/performance-testing-k6/actions/workflows/ci.yml)

Performance tests (k6, Prometheus, Grafana) for the API of the
[Toolshop practice application](https://github.com/testsmith-io/practice-software-testing), tag 2.0
(MIT). The aim is not a pile of graphs: it is to say **how much traffic this API takes, what runs
out first, how we know, and what a pull request may not make slower**.

Every number below was measured on one Windows machine under fixed container limits. None of it is
production capacity.

## What it shows

- **A baseline with its variation**: five runs of five minutes at 1200 journeys per minute
  (about 127 requests per second), no failed requests. Read p95 is 6 to 7 ms and moves by less than
  0.4 ms between runs ([numbers](baseline/baseline.md)).
- **Where it stops keeping up**: between 3600 and 4200 journeys per minute (about 390 to 430
  requests per second). The CPU of the API container is the limit (1.99 of 2 cores); the database,
  nginx and k6 have room. Overload shows as waiting, not as errors: not one request failed
  ([stress, spike, soak](docs/stage-4-stress-spike-soak.md)).
- **Experiments, one change at a time, three runs each**: caching the Laravel configuration raised
  throughput at overload by 25% and cut read p95 from 2094 to 141 ms; doubling the PHP workers made
  it 6% worse; turning the application cache off cost 30% of throughput
  ([experiments](docs/stage-5-experiments.md)).
- **A finding no response-time graph shows**: under concurrent orders, different orders get the same
  invoice number although every request answers 201 (0 duplicates with one user, 25 and 18 with
  two and twenty; [stage 2](docs/stage-2-scenarios.md)).
- **A test environment that lied, caught and fixed**: a 2-hour soak was ruined when the test mail
  server ran out of memory, and the failed orders were under the 1% error target. Failed writes are
  now checked on their own ([stage 4](docs/stage-4-stress-spike-soak.md)).
- **A gate that has been seen to fail**: a pull request with a planted 600 ms delay fails; the same
  code without it passes three times in a row ([stage 6](docs/stage-6-ci.md)).

A short reading of the results for someone who does not read graphs:
[results report](docs/results-report.md).

## Run it

Needs Docker, Git and Python 3.12 or later. k6 itself runs as a pinned container; nothing is
installed globally.

```
python scripts/stack.py smoke
```

This fetches the pinned sources, starts the application with its monitoring and runs the smoke
test. The live dashboard is at <http://127.0.0.1:3000/d/toolshop-performance>.

| Command | Effect | Time |
|---|---|---|
| `python scripts/stack.py measure mixed.js` | reset, add test data, run the traffic mix | 5 min |
| `python scripts/stack.py run <script.js>` | any script from `k6/`, without resetting | |
| `python scripts/stack.py data 5000` | test users and 5000 more products | |
| `python scripts/baseline.py` | five 5-minute runs; rewrites `baseline/` | 30 min |
| `python scripts/load.py stress` | or `spike`, or `soak` (2 hours); rewrites `results/` | 15 min to 2 h |
| `python scripts/experiments.py` | one setting at a time, 18 runs | 75 min |
| `python scripts/stack.py reset` | same data, empty cache | |
| `python scripts/stack.py down` | stop and delete the volumes | |

Only run these scripts against the local stack they start. The baseline script stops when a container
of another project starts during a run, because it would change the numbers.

## Checks

```
uv run ruff check . && uv run mypy && uv run pytest
```

42 unit tests, about a quarter of a second. They test the tooling (baseline, comparison with the
baseline, load profiles, the stack script), not the application.

## How it works

```
k6 (container) ──> nginx ──> PHP-FPM (Laravel API) ──> MariaDB          mail catcher
   │                  │            │                       │
   └─ remote write ──>┴── cAdvisor, PHP-FPM and MariaDB exporters ──> Prometheus ──> Grafana
```

| Part | Where |
|---|---|
| The stack and its limits (every number depends on these) | `docker/compose.yml` |
| One entry point for start, reset, data, measured run | `scripts/stack.py` |
| Journeys and traffic mix (80 / 15 / 3 / 2), thresholds | `k6/mixed.js`, `k6/lib/` |
| Smoke test, saturation spike, order concurrency probe | `k6/smoke.js`, `k6/spike-saturation.js`, `k6/orders-concurrency.js` |
| Baseline and per-endpoint limits | `scripts/baseline.py`, `baseline/` |
| Stress, spike and soak profiles | `scripts/load.py`, `results/` |
| Configuration experiments | `scripts/experiments.py`, `docker/experiments/` |
| Comparison of a run with the baseline | `scripts/compare.py` |
| Pipeline | `.github/workflows/ci.yml` |

## Documents

- [Test strategy](docs/test-strategy.md): load model, traffic assumptions, targets, what is out of scope
- [Results report](docs/results-report.md): for a reader who does not read graphs
- [Metrics](docs/metrics.md): the measured values in one place
- Stage notes: [1 spikes](docs/stage-1-spikes.md) · [2 scenarios and data](docs/stage-2-scenarios.md) ·
  [3 baseline](docs/stage-3-baseline.md) · [4 stress, spike, soak](docs/stage-4-stress-spike-soak.md) ·
  [5 experiments](docs/stage-5-experiments.md) · [6 CI and the gate](docs/stage-6-ci.md)
- Decisions: [k6 as a pinned container](docs/adr/0001-k6-as-a-pinned-container.md) ·
  [Prometheus, not InfluxDB](docs/adr/0002-prometheus-not-influxdb.md) ·
  [open load model](docs/adr/0003-open-load-model.md) ·
  [sources in a volume, not a bind mount](docs/adr/0004-sources-in-a-volume.md) ·
  [limits from measured variation](docs/adr/0005-limits-from-measured-variation.md) ·
  [the nightly job warns before it blocks](docs/adr/0006-nightly-warns-before-it-blocks.md)

## Limits, stated

- **One machine.** Windows 11, Docker Desktop with 32 CPUs, containers capped (API 2 CPU, database
  1 CPU, nginx 0.5 CPU). The CI runner has its own baseline, kept apart.
- **The traffic mix is an assumption.** There is no real traffic data; 80 / 15 / 3 / 2 is a guess
  written down so it can be disputed.
- **Mostly warm cache and the small seed data set.** The large data set was not used under load.
- **One run per stress, spike and soak result.** Their variation is not measured. The baseline has
  five runs.
- **No profiler.** The explanation for why the configuration cache helps is a likely reason, not a
  measurement.
- **Not covered on purpose:** any host we do not own, browser-side performance, registration (it
  calls an external service), capacity claims about production, distributed load, changes to
  Toolshop code.
- **The nightly comparison has not been proven on a planted regression;** only the pull request
  gate has.

## Licence

[MIT](LICENSE). Toolshop is cloned at run time from upstream (tag 2.0, MIT) and is not copied here.
