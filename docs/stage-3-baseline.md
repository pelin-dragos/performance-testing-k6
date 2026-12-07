# Stage 3: baseline and variation

The numbers are in [`baseline/baseline.md`](../baseline/baseline.md) (generated). This note says how they were obtained and how to read them. Measured 2026-12-07.

## How the load was chosen

One-minute probes, one run each:

| Journeys per minute | Requests/s | API CPU peak (of 2 cores) | Overall p95 |
|---|---|---|---|
| 600 | 60 | 0.44 | 14 ms |
| 1200 | 115 | 0.78 | 13 ms |
| 2400 | 229 | 1.40 | 13 ms |
| 4800 | 340 | 2.00 | 263 ms |

The baseline uses 1200 journeys per minute, about 40% of the API's CPU limit. It stands for "normal traffic" by assumption only. The saturation point lies somewhere between 2400 and 4800; finding it is stage 4.

These probes dropped some iterations because k6 created virtual users during the run, so the runs were not valid by our own threshold and their numbers are only indicative. `mixed.js` now creates them up front; the baseline runs dropped none.

## What the baseline shows

Five runs of five minutes, about 39,000 requests each, no failed requests, no dropped iterations.

- Medians of every endpoint except sign-in differ by less than 0.7 ms between runs, and p95 of catalogue and cart reads by less than 0.4 ms. The list of own orders varies more (14.4 to 16.2 ms).
- Writes vary more: guest order p95 42.8 to 46.0 ms.
- **p99 of orders is not stable.** In four runs it stayed between 46 and 83 ms; in the fifth it was 424 ms (signed-in) and 727 ms (guest). With 120 to 180 orders per run, p99 rests on one or two requests. **Cause unknown**; to look at in stage 4 or 5. No limit is set on p99.

## Limits

For each endpoint with at least 100 requests per run: slowest p95 of the five runs plus the range between runs, at least 5 ms. A later run under the same conditions that exceeds it is worth investigating. Sign-in has too few requests (22 per run) and gets none.

Separately, `mixed.js` fails if the p95 of all reads exceeds 500 ms, errors reach 1% or iterations are dropped. The 500 ms target is our assumption, not a business requirement.

Nothing compares a run with these limits automatically yet; that is stage 6.

## What the baseline does not show

- The five runs were back to back in one session. Variation between days, after a restart or on another machine is unmeasured, so the limits may prove too tight.
- A first attempt was discarded: a container of another project started during the second run. The script refuses to continue when that happens. It checks containers only, not other programs on the host.
- Warm cache and the small seed data set only.
- Registration is not part of it, and sign-in barely.
