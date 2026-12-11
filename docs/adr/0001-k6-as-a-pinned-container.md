# 0001. k6 as a pinned container

**Context.** k6 was not installed on the development machine, and a load number is only comparable
with another one made by the same k6 version. CI needs the same tool.

**Decision.** k6 runs as the official image, pinned by version and digest (`grafana/k6:2.4.0@sha256:…`),
in the same Docker network as the application and with its own CPU and memory limit. No global
install. The scripts under `k6/` are mounted read-only.

**Consequences.** The same k6 locally and in CI, and requests do not leave the Docker network
(no `localhost` trap on Windows). The generator's CPU is limited separately and watched, so a run
where k6 itself is the bottleneck is recognised and discarded. The price: starting a run costs a
container start, and the digest is updated by hand when k6 is upgraded.
