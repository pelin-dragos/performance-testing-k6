# Results report

For a reader who does not read graphs. Every statement is backed by a measurement in this
repository; the link after each one says where. All of it was measured on one machine under fixed
limits and **says nothing about production**.

## The short version

1. **Under normal traffic the API is fast and steady.** At the assumed normal load (1200 visits a
   minute) pages answer in about 7 thousandths of a second for 95% of requests, and five repeats
   agree within a fraction of a millisecond. [Baseline](../baseline/baseline.md)
2. **It keeps up to about three times that load, then falls behind.** Between 3600 and 4200 visits
   a minute the API's processor is full. Beyond that, requests queue up and the slowest 5% take two
   seconds or more. [Stress](stage-4-stress-spike-soak.md)
3. **Overload does not look like an outage.** Not one request failed, even at five times the normal
   load. They just wait. A monitor that only counts errors would have said everything was fine.
   [Stress](stage-4-stress-spike-soak.md)
4. **It recovers on its own.** After a sudden fivefold jump lasting a minute, the service was back
   to normal within a minute of the load dropping. [Spike](stage-4-stress-spike-soak.md)
5. **A cheap setting change gave the biggest gain.** Caching the application's configuration
   raised the load it can carry by a quarter and made the slowest requests under overload fifteen
   times faster. More workers did not help; they made it slightly worse. [Experiments](stage-5-experiments.md)
6. **There is a real defect that speed tests do not show.** When several customers order at once,
   different orders can receive the same invoice number, and every one of them is told "success".
   [Stage 2](stage-2-scenarios.md)
7. **One slow neighbour can slow everything.** When the test mail server died, every order failed
   (slowly, holding a worker for about 4 seconds each), and ordinary page loads, which send no mail, went from 7 thousandths of a
   second to 2 seconds. Orders had been saved before the failure was reported, so a customer who
   retried would order twice. [Soak](stage-4-stress-spike-soak.md)

## What to do with this

| Finding | Suggested action | Confidence |
|---|---|---|
| The API's CPU is the first limit | cache the configuration in production mode; check CPU before adding workers | measured, three runs per variant |
| Invoice numbers repeat under concurrency | give the number a database constraint and generate it under a lock | cause read from the code, not proven |
| A failing mail server holds up orders and reads | send mail outside the request, with a short timeout | likely cause, not proven |
| Error rate alone cannot see overload | alarm on latency and queue length too | measured |

## What this report cannot tell you

- **How many real users it supports.** The traffic mix and the "normal" load are assumptions; the
  machine is not production.
- **Whether it holds for a day or a week.** The longest run was two hours. API memory was still
  rising slowly (about 2 MB an hour) at the end; that may be a leak or a cache filling.
- **How much results vary on other days or machines.** The baseline has five runs back to back; the
  stress, spike and soak results are single runs.
- **Why the configuration cache helps so much.** No profiler was used.
- **Behaviour with a large database or a cold cache under load.** Not run.

## How it was measured

Container limits are fixed (API 2 CPUs, database 1, web server 0.5), load comes from k6 in its own
container, and the application's own metrics are collected by Prometheus. Runs where the load
generator could not keep up, or where another container disturbed the machine, were discarded.
Details: [test strategy](test-strategy.md).
