# Metrics

Values from the stage notes, in one place. Conditions: Windows 11, Docker Desktop (32 CPUs), API 2
CPU / 1 GB, database 1 CPU / 1 GB, nginx 0.5 CPU, k6 1 CPU / 1 GB; k6 2.4.0; warm cache; seed data
plus 50 test users. Not production capacity.

## Per scenario

| Scenario | Load | Throughput | Read p95 | Write p95 (orders) | Failed |
|---|---|---|---|---|---|
| Baseline, 5 runs x 5 min | 1200 journeys/min | 127.1-127.5 req/s | 6.2-7.0 ms | 43-45 ms | 0 |
| CI runner baseline, 3 runs x 3 min | 600 journeys/min | 63.4-63.5 req/s | see `ci-baseline/baseline.json` | | 0 |
| Soak, 2 h | 1200 journeys/min | 931903 requests in total | 7 ms in all ten parts | 36-39 ms | 0 |
| Stress, last step that holds | 3600 journeys/min | 388 req/s | 69 ms | | 0 |
| Stress, first step that misses 500 ms | 4200 journeys/min | 428 req/s | 2.0 s | | 0 (journeys dropped) |
| Spike, peak | 6000 journeys/min | | 2.6 s | | 0 |

## Breaking point

Between 3600 and 4200 journeys per minute (about 390 to 430 requests per second). The exact point
was not searched for. The API's CPU is 1.94 of 2 cores at 3600 and 1.99 at 4200.

## Run-to-run variation (baseline, 5 runs)

| Quantity | Range between runs |
|---|---|
| Throughput | 127.1-127.5 req/s |
| Median of every endpoint except sign-in | under 0.7 ms |
| p95 of catalogue and cart reads | under 0.4 ms |
| p95 of guest order | 42.8-46.0 ms |
| p99 of orders | stable in four runs (46-83 ms), 424 and 727 ms in the fifth; cause unknown |

## Experiments (3 runs each, at overload)

| Change | Requests/s | Read p95 | API CPU at normal load |
|---|---|---|---|
| Control | 415 | 2094 ms | 0.70 cores |
| Configuration cached | 518 (+25%) | 141 ms (-93%) | 0.51 (-27%) |
| 10 PHP workers instead of 5 | 389 (-6%) | 2294 ms (+10%) | no difference |
| `APP_DEBUG=false` | -1% | no difference | no difference |
| OPcache stops checking files | no difference | no difference | no difference |
| No application cache | 292 (-30%) | 3719 ms (+78%) | 0.90 (+29%) |

## Pipeline

| Item | Value |
|---|---|
| Pull request gate (lint, types, smoke, 2 min load) | passed 3 of 3 clean runs; failed on the planted 600 ms delay (read p95 about 22 s, 343 dropped iterations) |
| Nightly job duration | about 13 minutes (2026-12-10) |
| Unit tests | 42, about 0.25 s |
| Flaky tests | none observed in the 3 clean runs; the nightly history is short |

## Other findings

| Finding | Number |
|---|---|
| Duplicate invoice numbers, 300 concurrent orders | 0 with 1 user, 25 with 2, 18 with 20 |
| Bind mount against Docker volume (same requests) | 107 ms against 8 ms median; 50 against 408 req/s |
| Mail server failure | 3695 orders answered 500 and 3695 invoices created; reads p95 7 ms to about 2 s |
