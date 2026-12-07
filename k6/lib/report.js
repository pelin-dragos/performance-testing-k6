// What a run writes down: a small JSON file per run (read by scripts/baseline.py) and a few lines
// on the console.
export const TREND_STATS = ["count", "med", "p(95)", "p(99)", "max"];

export const ENDPOINTS = [
  "GET /categories/tree",
  "GET /products",
  "GET /products?filter",
  "GET /products/search",
  "GET /products/{id}",
  "GET /products/{id}/related",
  "GET /carts/{id}",
  "GET /invoices",
  "POST /carts",
  "POST /carts/{id}",
  "POST /users/login",
  "POST /invoices",
  "POST /invoices/guest",
];

// k6 reports a filtered metric only if a threshold mentions it, so each endpoint gets one that
// always passes.
export function trackedThresholds() {
  return Object.fromEntries(
    ENDPOINTS.map((name) => [`http_req_duration{phase:load,name:${name}}`, ["max>=0"]]),
  );
}

export function summary(script) {
  return (data) => {
    const value = (metric, key) => data.metrics[metric]?.values[key] ?? 0;
    const endpoints = {};
    for (const name of ENDPOINTS) {
      const values = data.metrics[`http_req_duration{phase:load,name:${name}}`]?.values;
      if (values && values.count > 0) {
        endpoints[name] = {
          count: values.count,
          median: values.med,
          p95: values["p(95)"],
          p99: values["p(99)"],
        };
      }
    }
    const failedThresholds = Object.entries(data.metrics).flatMap(([metric, m]) =>
      Object.entries(m.thresholds ?? {})
        .filter(([, result]) => !result.ok)
        .map(([rule]) => `${metric}: ${rule}`),
    );
    const result = {
      journeysPerMinute: Number(__ENV.JOURNEYS_PER_MINUTE ?? 60),
      duration: __ENV.DURATION ?? "2m",
      cache: __ENV.CACHE ?? "warm",
      requests: value("http_reqs", "count"),
      requestsPerSecond: value("http_reqs", "rate"),
      failedRate: value("http_req_failed", "rate"),
      checksRate: value("checks", "rate"),
      droppedIterations: value("dropped_iterations", "count"),
      failedThresholds,
      endpoints,
    };

    const lines = Object.entries(endpoints).map(
      ([name, e]) =>
        `${name.padEnd(28)} n=${String(e.count).padStart(6)}  median ${e.median.toFixed(1)}  ` +
        `p95 ${e.p95.toFixed(1)}  p99 ${e.p99.toFixed(1)} ms`,
    );
    lines.push(
      `requests ${result.requests} (${result.requestsPerSecond.toFixed(1)}/s), ` +
        `failed ${(result.failedRate * 100).toFixed(2)}%, ` +
        `dropped iterations ${result.droppedIterations}`,
      failedThresholds.length ? `FAILED: ${failedThresholds.join("; ")}` : "thresholds passed",
    );
    return {
      stdout: `\n${lines.join("\n")}\n`,
      [`/reports/${script}.json`]: JSON.stringify(result, null, 2),
    };
  };
}
