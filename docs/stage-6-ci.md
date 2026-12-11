# Stage 6: CI/CD and the gate

Built 2026-12-09, proven 2026-12-11. Workflow: [ci.yml](../.github/workflows/ci.yml).

## What runs when

| Trigger | Job | What it does | Blocks a merge? |
|---|---|---|---|
| Pull request, push to `main` | Lint, types and unit tests | `ruff`, `mypy`, `pytest` on the scripts | yes (required check) |
| Pull request, push to `main` | Smoke test and short load | starts the stack, runs the smoke test, then 2 minutes at 300 journeys per minute (a quarter of the baseline) against the thresholds of `k6/mixed.js` | yes (required check) |
| Nightly 03:23 UTC, manual | Nightly load against the baseline | 3 runs of 3 minutes at 600 journeys per minute, compared per endpoint with `ci-baseline/baseline.json` | warns; blocks only if the repository variable `PERF_GATE_BLOCKING` is `true` |
| After the nightly job | Publish the report | HTML comparison to the `gh-pages` branch | no |

The pull request gate is deliberately coarse: failed requests, failed orders, dropped iterations and a read p95 above 500 ms. A shared CI runner varies too much to block on small differences. Fine differences are the nightly job's task, and it only warns until the variation of the runner is understood.

## Proof by planting

A gate that has never failed is not proven. Pull request #6 added a 600 ms delay to every API request (a PHP `auto_prepend_file`, on a branch that was never merged).

| Branch | Result | Detail |
|---|---|---|
| planted delay (#6) | **failed** | read p95 about 22 s (limit 500 ms) and 343 dropped iterations; the failing step was the short load, the smoke test and lint passed |
| clean (#7) | passed 3 times in a row | same code, three runs |

The planted branch and its pull request were closed without merging.

## Decisions and findings

- **Dependabot and the database image.** The bump of `yobasystems/alpine-mariadb` from 10.6 to 10.11 (#4) is a minor update, so the existing "ignore major versions" rule did not catch it; the container exited with code 2 and the stack never started. The database is part of the measured system, so the image is now ignored by Dependabot and upgraded by hand with a new baseline.
- **Baseline from the runner, not from a laptop.** `ci-baseline/baseline.json` was recorded by a manual run on a GitHub runner (3 runs, 600 journeys per minute, 63.4-63.5 requests/s, 0 failures). A laptop baseline would make every nightly run look slower.
- **Warn first, block later.** Write endpoints vary a lot between runs, so their limits are wide and read limits are tight. Turning on `PERF_GATE_BLOCKING` is a decision for after a few weeks of nightly data.

## Not covered

- The nightly comparison has never been proven to fail on a planted regression; only the pull request gate has.
- Runner variation over time is still being collected (nightly runs since 2026-12-10).
