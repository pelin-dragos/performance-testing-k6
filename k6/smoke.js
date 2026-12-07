// Smoke test: one user takes every journey once. It answers "do the scripts and the application
// work?", not "how fast is it?", so there is no latency threshold here.
// Needs the test users: `stack.py smoke` and `stack.py measure` create them.
import { loadCatalogue } from "./lib/data.js";
import { browse, guestOrder, signedInOrder } from "./lib/journeys.js";

export const options = {
  vus: 1,
  iterations: 2,
  thresholds: {
    checks: ["rate==1"],
    http_req_failed: ["rate==0"],
  },
};

export const setup = loadCatalogue;

export default function (catalogue) {
  browse(catalogue);
  guestOrder(catalogue);
  signedInOrder(catalogue);
}
