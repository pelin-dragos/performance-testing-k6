# 0005. Regression limits from measured variation

**Context.** There is no business SLA to copy a limit from, and a limit guessed before measuring is
either so loose that it never fires or so tight that it fires on noise.

**Decision.** Two separate things. A stated target for the report (read p95 under 500 ms, errors
under 1%), written as our assumption. And a per-endpoint regression limit: the slowest p95 of the
five baseline runs plus the range between runs, at least 5 ms. Endpoints with too few requests (sign-in:
22 a run) get no limit, and p99 of orders gets none, because one or two requests decide it.
Failed writes are checked on their own: orders are under 1% of requests, so the total rate stayed at
0.77% while every order failed.

**Consequences.** The limits are defensible ("this is what five runs allowed"). The price: five runs
back to back in one session do not show variation between days or machines, so the limits may
prove too tight and the nightly job only warns ([0006](0006-nightly-warns-before-it-blocks.md)).
