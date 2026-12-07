// Stage 1 spike, not a load test: how far can requests per second be pushed, and is the limit
// in the application or in the load generator? One read (product detail by ID, cached after first use), rising arrival rate.
import http from "k6/http";
import { check } from "k6";

const BASE_URL = __ENV.BASE_URL;

export const options = {
  discardResponseBodies: false,
  scenarios: {
    ramp: {
      executor: "ramping-arrival-rate",
      startRate: 25,
      timeUnit: "1s",
      preAllocatedVUs: 100,
      maxVUs: 300,
      stages: [25, 50, 100, 200, 400, 800].flatMap((target) => [
        { target, duration: "5s" },
        { target, duration: "25s" },
      ]),
    },
  },
};

export function setup() {
  return http.get(`${BASE_URL}/products`, { tags: { name: "setup" } }).json("data").map((p) => p.id);
}

export default function (ids) {
  const id = ids[Math.floor(Math.random() * ids.length)];
  const response = http.get(`${BASE_URL}/products/${id}`, { tags: { name: "GET /products/{id}" } });
  check(response, { "status 200": (r) => r.status === 200 });
}
