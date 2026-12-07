// A probe, not a load test: many guest orders at once, to check data integrity under concurrency.
// Run it with `stack.py measure`, then count repeated invoice numbers (docs/stage-2-scenarios.md).
// VUS=1 is the control: the same 300 orders, one at a time.
import { loadCatalogue } from "./lib/data.js";
import { guestOrder } from "./lib/journeys.js";

export const options = {
  vus: Number(__ENV.VUS ?? 20),
  iterations: 300,
  thresholds: { checks: ["rate==1"] },
};

export const setup = loadCatalogue;
export default guestOrder;
