# Stage 1: foundation and spikes

Measured on 2026-12-07 on one Windows 11 machine (Docker Desktop 29.9.3, 32 CPUs, 31 GB). Unrelated containers were running at the same time. **These are spike results, one run each: they are not a baseline and say nothing about capacity.**

Container limits: API 2 CPU / 1 GB, MariaDB 1 CPU / 1 GB, nginx 0.5 CPU / 256 MB, mail catcher 0.5 CPU / 256 MB, k6 1 CPU / 1 GB. Tool versions are pinned by digest in `docker/compose.yml`.

## Finding that changed the setup: the bind mount was the bottleneck

The first setup mounted the PHP sources from the Windows disk, as the earlier projects do. Same requests (`GET /products/{id}`), same limits, measured A, B, A with a small script over `127.0.0.1`:

| Sources | Median, one at a time | p95 | Throughput, 20 concurrent |
|---|---|---|---|
| Bind mount | 107 ms | 113 ms | 50 req/s |
| Docker volume | 8 ms | 9 ms | 408 req/s |
| Bind mount again | 108 ms | 114 ms | 51 req/s |

The sources are now copied into a volume by the setup step. Without this, every later number would have described file sharing. The effect was measured on Windows only.

A second trap: calling `localhost` from Windows added about 2 s per request in that script (probably IPv6 tried first while the port is published on IPv4 only; the cause was not isolated). Scripts on the host use `127.0.0.1`. k6 runs inside the Docker network and is not affected.

## Spike 1: k6 → Prometheus → Grafana

Works. k6 pushes through its `experimental-prometheus-rw` output; the dashboard is provisioned from the repository.

Limitation: the p95/p99 series look cumulative since the start of the run, so they react slowly to a change. To decide in stage 2: native histograms, which allow percentiles over a time window.

## Spike 2: exporters

cAdvisor, mysqld-exporter and php-fpm_exporter all work on Docker Desktop.

One fix was needed: with the PHP-FPM status page on the same listener as the application, its metrics disappeared exactly when the pool was full. It now has its own listener (`pm.status_listen`).

`php-fpm_exporter` has had no release since 2022. cAdvisor needs the Docker socket and host paths: acceptable on a local or CI machine only.

## Spike 3: can the load generator saturate the application?

Yes. `k6/spike-saturation.js` raises the arrival rate on one cached read:

- up to 400 req/s: no requests waiting, response times in milliseconds;
- above that: throughput stays around 435–445 req/s, about 300 requests wait for a PHP-FPM worker, p95 reaches about 0.7 s, k6 drops iterations; no request failed;
- at that point the API container reaches its 2 CPU limit and all 5 workers are busy; k6 uses about 0.2 of its 1 CPU; MariaDB is idle.

**Open:** CPU limit and pool size are reached together, so this run cannot say which one limits first. That is an experiment for stage 5.

## Spike 4: an order through the API

Cart → add item → guest invoice (cash on delivery) works without a token and is part of the smoke test. The checkout sends its e-mail inside the request. With the volume, the slowest guest order seen in a 5-order run was 38 ms.

## Not verified

- A clean clone: the sources here were cloned from a local copy of the same pinned commit, with PHP dependencies already present.
- Linux and GitHub Actions.
- Signed-in orders, login and registration (stage 2).
