# Stage 5: bottleneck analysis and experiments

Measured 2026-12-09, same machine and limits as the earlier stages. Numbers: [experiments](../results/experiments.md) (generated). **Three runs per variant**, one change at a time, variants taking turns in a different order each round. Each run is 30 s warm-up, 60 s at the normal load of 1200 journeys per minute, then 90 s at 4800 (more than the application can take). The hypotheses were written in `scripts/experiments.py` before the first measured run.

A change counts as a difference only if its three runs do not overlap the control's three. With three runs this is a crude rule; it protects against calling noise an effect, not against small real effects.

## Bottleneck conclusion

*Written by Claude at the user's request, from the stress run of stage 4 and the experiments below.*

The application stops keeping up between 3600 and 4200 journeys per minute (about 390 to 430 requests per second). The limit is the **CPU of the API container**: it reaches 1.99 of its 2 cores while the PHP queue grows from 28 to 742. The database (0.14 of 1 core), nginx and k6 have room, memory is flat, and nothing fails: overload shows up as waiting.

Evidence from the experiments, beyond the stress run:

- Doubling the PHP workers did not help; it lowered throughput by 6%. With the CPU already full, more workers only share the same CPU.
- Anything that spends less CPU per request raised capacity: caching the configuration cut API CPU by 27% at the normal load and raised overload throughput by 25%.
- Anything that spends more CPU per request lowered it: without the application cache the API used 29% more CPU and throughput fell by 30%.

Not shown: *which* part of a request costs the CPU. No profiler was used, so the explanations below are likely reasons, not measurements.

## Results

| Change | Hypothesis | API CPU at normal load | Requests/s at overload | Read p95 at overload | Verdict |
|---|---|---|---|---|---|
| 10 PHP workers instead of 5 | no gain, CPU is the limit | no difference | 415 → 389 (-6%) | 2094 → 2294 ms (+10%) | hypothesis held; **rejected as a fix**, slightly worse |
| OPcache stops checking files | no difference | no difference | no difference | no difference | hypothesis held; keep default |
| `APP_DEBUG=false` | slightly less CPU | no difference | -1% | no difference | hypothesis **wrong**: no measurable effect here |
| Laravel configuration cached (`artisan config:cache`) | clearly less CPU, more requests | 0.70 → 0.51 cores (-27%) | 415 → 518 (+25%) | 2094 → 141 ms (-93%) | hypothesis held, effect larger than guessed; **keep** |
| No application cache (array driver) | more database work, slower | 0.70 → 0.90 cores (+29%) | 415 → 292 (-30%) | 2094 → 3719 ms (+78%) | hypothesis held; shows what the cache is worth |

Other readings:

- Read p95 at the normal load: 7.4 ms for the control, 5.7 with cached configuration (-23%), 11.9 without the application cache (+60%).
- Without the application cache the database used 0.235 cores instead of 0.054, 4.4 times as much, and still had room. The API also used more CPU, probably because it builds the query results itself.
- Not a single request failed in any of the 18 runs.
- Control runs are within 1% of each other for throughput at overload (414 to 417); the baseline of stage 3 (7 ms read p95) is reproduced.

## What remains unknown

- **Why the configuration cache helps this much.** Likely reason: without it Laravel reads the `.env` file and every configuration file on each request. Not profiled.
- **The new breaking point.** Overload at 4800 journeys per minute now keeps read p95 at 141 ms with the cached configuration, so the point where the 500 ms target breaks moved up. It was not searched for again.
- **Combinations.** Each change was tested alone. For example a larger pool might help once the CPU per request is lower; not tested.
- **Debug mode** may matter for errors and logging, which this load barely produces.
- Only the file and array cache drivers were compared; Redis would need another container.
- JIT is configured but has no buffer (`opcache.jit_buffer_size=0`), so it is off. Not tested.
- Three runs on one machine on one day.

## An interrupted first attempt

The first run of the experiments stopped after 8 of 18 runs, when Docker went down; the cause was not established. Its partial data was not used. The whole experiment was repeated.
