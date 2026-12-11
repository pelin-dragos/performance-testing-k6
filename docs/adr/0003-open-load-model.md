# 0003. Open load model

**Context.** A load test can hold the number of simulated users fixed (closed model) or hold the
arrival rate fixed (open model). In a closed model a slow server slows its own users down, so the
load falls exactly when it should rise.

**Decision.** Load, stress, spike and soak use an arrival rate (journeys per minute). Fixed users are
used only for the smoke test. Virtual users are created up front, and if k6 cannot start a journey
on time it counts it as a dropped iteration; a run with any dropped iteration is invalid for
comparison.

**Consequences.** Overload shows as queueing and dropped iterations, not as a quietly reduced load.
The price: above the breaking point the plateau of latency (about 2.6 s) is partly made by the test,
because k6 drops journeys once its users are all waiting, where real visitors would keep arriving.
The report says so and reads those numbers as "does not keep up", not as "users wait 2.6 s".
