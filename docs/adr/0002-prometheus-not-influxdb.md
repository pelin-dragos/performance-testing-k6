# 0002. Prometheus, not InfluxDB

**Context.** k6 can write its metrics to Prometheus (remote write) or InfluxDB. Response times alone
cannot say where the bottleneck is, so the application's own resource use has to sit next to them.

**Decision.** Prometheus, with cAdvisor (CPU and memory per container), the PHP-FPM exporter (busy
workers, queue) and the MariaDB exporter, shown in one provisioned Grafana dashboard. k6 sends native
histograms, so percentiles are computed over a window instead of since the start of the run.

**Consequences.** One store for k6 and the containers, and the queue length and CPU used for the
bottleneck argument come from the same time axis as the latency. The k6 Prometheus output is still
experimental and prints deprecation warnings, so it is checked on every k6 upgrade. `php-fpm_exporter`
has had no release since 2022, and cAdvisor needs the Docker socket: acceptable for a local or CI
stack only.
