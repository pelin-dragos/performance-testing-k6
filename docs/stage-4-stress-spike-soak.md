# Stage 4: stress, spike and soak

Measured 2026-12-08, same machine and limits as the baseline. Numbers per step: [stress](../results/stress.md), [spike](../results/spike.md) (generated). [soak](../results/soak.md). **One run of each** (the soak was run twice; the first attempt was broken by the test mail server).

All three use the traffic mix of the baseline, with a warm cache. They do not fail on slow responses: their purpose is to find where things go wrong.

## Stress: where it stops keeping up

| Journeys/min | Requests/s | Read p95 | API CPU (limit 2) | What happens |
|---|---|---|---|---|
| 1200 | 129 | 7 ms | 0.65 | as in the baseline |
| 2400 | 260 | 8 ms | 1.26 | all 5 PHP workers busy at times |
| 3000 | 325 | 10 ms | 1.61 | |
| 3600 | 388 | 69 ms | 1.94 | queue appears (up to 28) |
| 4200 | 428 | 2.0 s | 1.99 | **target missed**: queue 742, journeys dropped |
| 4800 | 400 | 2.6 s | 1.94 | |
| 6000 | 394 | 2.7 s | 1.99 | |

- Under these limits the application keeps the 500 ms target at 3600 journeys per minute (about 390 requests/s) and misses it at 4200. The exact point in between was not searched for.
- **What is saturated:** the API container's CPU. Database (0.14 of 1), nginx (0.15 of 0.5) and k6 (0.22 of 1) have room. All 5 PHP workers are also busy; whether more workers would help with the same CPU is a stage 5 experiment.
- **No request failed.** Overload shows up as waiting, not as errors, so an error-rate check alone would have reported a healthy system.
- API and database memory stayed flat (about 95 and 165 MB).

### Read the overload latencies with care

The plateau at about 2.6 s is partly made by the test. k6 may use a limited number of virtual users; once all are waiting, further journeys are dropped instead of queued (7102 dropped in total). Real visitors would not stop arriving, so waiting times would likely be worse. Above 4200 the numbers say "it does not keep up", not "users wait 2.6 s".

## Spike: does it come back

From 1200 to 6000 journeys per minute in 10 s, held for 60 s, then back.

| Time | Read p95 | PHP queue | Dropped |
|---|---|---|---|
| before | 7 ms | 0 | 0 |
| peak | 2.6 s | 1032 | 1710 |
| 0–30 s after | 1.5 s | 846 | 166 |
| 30–60 s after | 7 ms | 0 | 0 |

It recovered without intervention: normal again in the window 30 to 60 s after the load dropped, and it stayed normal for the remaining two and a half minutes. No request failed. The recovery step of the stress run showed the same pattern: a backlog still draining after the rate had fallen (read p99 1.2 s over that step).

## Duplicate invoice numbers under the realistic mix

After the spike run, 3 of the invoices created during it repeat an existing number (581 new orders). The stage 2 finding also appears without a dedicated concurrency probe.

## Soak: first run, broken by the mail server

Run on 2026-12-08, 2 hours at 1200 journeys per minute: [numbers](../results/soak-mail-outage.md). 921209 requests, 1407 journeys dropped. **It does not answer the soak question**, because our own test environment failed half way. It showed something else.

| Time into the run | What happened |
|---|---|
| 0 to 58 min | as in the baseline: read p95 7 ms, no failures |
| about 58 min | response times jump; the PHP queue reaches 373 |
| about 59 min | `mailcatcher`, the test mail server, is killed for running out of memory |
| to the end | every order answers HTTP 500; read p95 about 2 s |

**Cause in the test environment.** `mailcatcher` kept every message in memory, including those of earlier runs: 59 MB before the stress run, 253 MB of its 256 MB after the spike. So the soak started with it already full. It most likely lived on swap until that ran out too. Resetting the database did not reset it.

**What it showed about the application** (it sends mail inside the order request):

- **The order is saved, then the customer is told it failed.** 3695 orders answered 500, and 3695 invoices were created after the mail server died. A customer who tries again would order twice.
- **A dependency of checkout slowed down browsing.** Reads do not send mail, yet their p95 went from 7 ms to about 2 s. Likely reason, not proven: each order held one of the 5 PHP workers for about 4 s while the mail host name failed to resolve.
- The configuration sets no mail timeout of its own (`'timeout' => null`).

This applies to the `local` environment the stack runs in, where the controller sends the mail.

**What it showed about our checks.** Orders are under 1% of all requests, so with every order failing the total failure rate was 0.77%, under the 1% target. The report said "slow reads" and nothing about errors.

**Fixed:** `mailcatcher` keeps 100 messages (it stayed near 49 MB through 12000 test messages); `mixed.js` and the profile reports now check failed writes separately. With the mail server stopped on purpose, `mixed.js` now fails on that rule alone, while the total rate is 0.80%.

## Soak: repeated after the fix

2 hours at 1200 journeys per minute, 2026-12-08: [numbers per 12-minute part](../results/soak.md). One run.

- 931903 requests, no failed request, no dropped journey, no container restarted or out of memory.
- Response times did not drift: read p95 7 ms in all ten parts, p99 9 to 11 ms, write p95 36 to 39 ms.
- 7200 orders. 17 invoice numbers are surplus duplicates.

Memory, average per part, first to last (MB):

| Container | First | Last | Shape |
|---|---|---|---|
| API (limit 1024) | 91 | 95 | rises in every part, about 2 MB an hour |
| database (limit 1024) | 149 | 155 | rises in every part; the data grows too |
| mail server (limit 256) | 41 | 43 | flat after the start |
| k6 (limit 1024) | 110 | 293 | rises steadily |

**What this does and does not show.** No degradation within two hours. API memory had not levelled off at the end; the run cannot tell a slow leak from caches that are still filling. The plan says to run longer if memory is still moving, so a longer run is the way to settle it. Before that, the load generator needs a look: at about 100 MB an hour k6 would reach its limit after roughly nine hours.

API CPU was a little lower in the last three parts (0.62 against 0.68 cores) at the same request rate; not explained.

## Corrected during this stage

The first spike report showed 7102 dropped journeys before the peak. They were the stress run's counter, carried forward by the monitoring query. The report now reads stored samples from the run only, and the per-step values add up to k6's own total for both runs. The tables were regenerated from the stored data, without running again.

## Still open

- One run of each; variation is unmeasured.
- The stress and spike runs were made before the mail limit. The mail server stayed under its memory limit during them.
- The application log is not cleared between runs and had reached 260 MB.
- The unstable p99 of orders from the baseline is not explained.
- Cold cache and the large data set were not used.
