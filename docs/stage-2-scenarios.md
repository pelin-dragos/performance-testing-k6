# Stage 2: scenarios and test data

Measured on 2026-12-07 on the same machine and limits as [stage 1](stage-1-spikes.md). **Single runs at low load: they show that the scripts work, not how fast the application is.**

## Journeys

| Journey | Share | What it does |
|---|---|---|
| browse | 80% | category tree, sorted page, filter, search, product and related products |
| cart | 15% | create a cart, look at and add 1 to 3 products, open the cart |
| guest order | 3% | cart, then an order without an account |
| signed-in order | 2% | sign in, cart, order, list own orders |

The shares are an assumption: there is no real traffic data. `k6/mixed.js` starts journeys at a fixed rate (open model), with think time between steps. Every response is checked for status and content.

## Test data

- `stack.py data` adds 50 test users directly in the database; `stack.py data 5000` also adds 5000 product copies.
- `stack.py measure <script>` resets, adds the data and runs, so measured runs start from the same state.
- `mixed.js` has `CACHE=warm` (default) and `CACHE=cold`. Warming covers products, related products, search terms and the category tree, not every filter and sort combination.

## Checks run

| Check | Result |
|---|---|
| Smoke, all journeys | passes; three repetitions in a row |
| Mixed load, 60 journeys per minute, 7 minutes, warm | 2870 of 2870 checks, 0 failed requests, 0 dropped iterations, overall p95 13 ms |
| Token renewal, one user for 6 minutes (tokens last 5) | 2 sign-ins, 24 of 24 authorised requests |

## Finding: duplicate invoice numbers under concurrent orders

`k6/orders-concurrency.js` places 300 guest orders, all of which answer 201. Afterwards:

```sql
select count(*) - count(distinct invoice_number) from invoices;
```

| Users at once | Surplus duplicate numbers |
|---|---|
| 1 | 0 |
| 2 | 25 |
| 20 | 18 |

The 200 seeded invoices have no duplicates. Different orders receive the same number although no request fails, so response times and error rate do not show it. **Likely cause, from reading the code, not proven:** the number is derived from the highest existing one without a lock, and the column has no unique constraint. One run per level; the counts vary and should not be compared with each other.

## Other observations

- Registration is **not** load tested: its password rule calls an external breach-check service, and these tests send no traffic to hosts we do not own.
- Placing an order queues a stock update in the database, and this stack runs no queue worker, so the `jobs` table grows during a run and stock is never reduced.
- One category slug contains a space (`storage solutions`) and must be URL-encoded; unencoded, nginx answers 400.
- With 5000 extra products, the first (uncached) listing, filter, search and tree requests took 12–17 ms, the same as with the seed, one request at a time. Volume behaviour under load is still open.
- The checks in these scripts do not verify business rules such as totals; that is the job of project 1.

## Tooling

- Percentiles on the dashboard now cover the last 30 seconds (native histograms).
- k6 2.4.0 warns that `experimental-prometheus-rw` is deprecated and planned for removal in k6 v3, in favour of OpenTelemetry. It works with the pinned version; revisit before upgrading k6 to v3.
