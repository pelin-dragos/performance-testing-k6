// The traffic mix: mostly browsing, some carts, few orders. The proportions are our assumption,
// there is no real traffic data behind them. Journeys start at a fixed rate whatever the response
// time (open model), so a slow application cannot quietly reduce the load on itself.
//
//   JOURNEYS_PER_MINUTE  total journeys started per minute (default 60; the baseline uses 1200)
//   DURATION             default 2m
//   CACHE                warm (default) asks for the catalogue first; cold starts straight away
//   THINK                think-time multiplier (default 1)
import { loadCatalogue, warmCache } from "./lib/data.js";
import { browse, fillCart, guestOrder, signedInOrder } from "./lib/journeys.js";
import { summary, TREND_STATS, trackedThresholds } from "./lib/report.js";

const PER_MINUTE = Number(__ENV.JOURNEYS_PER_MINUTE ?? 60);
const DURATION = __ENV.DURATION ?? "2m";
const CACHE = __ENV.CACHE ?? "warm";
if (!["warm", "cold"].includes(CACHE)) throw new Error(`CACHE must be warm or cold, not ${CACHE}`);

// Percent of journeys. Orders are split between guests and signed-in customers.
const MIX = { browse: 80, cart: 15, guest: 3, member: 2 };

// Virtual users are created up front: creating them during the run drops iterations. A journey
// with think time takes up to about 15 seconds.
function scenario(name) {
  const vus = Math.ceil(((PER_MINUTE * MIX[name]) / 100 / 60) * 15) + 5;
  return {
    executor: "constant-arrival-rate",
    exec: name,
    rate: PER_MINUTE * MIX[name],
    timeUnit: "100m", // rate is "per 100 minutes", which keeps the percentages whole numbers
    duration: DURATION,
    preAllocatedVUs: vus,
    maxVUs: vus * 2,
  };
}

export const options = {
  setupTimeout: "3m",
  summaryTrendStats: TREND_STATS,
  scenarios: Object.fromEntries(Object.keys(MIX).map((name) => [name, scenario(name)])),
  thresholds: {
    ...trackedThresholds(),
    // Our own target for reads, an assumption and not a business requirement.
    "http_req_duration{phase:load,kind:read}": ["p(95)<500"],
    checks: ["rate>0.99"],
    http_req_failed: ["rate<0.01"],
    dropped_iterations: ["count==0"], // the generator could not keep up: the run is not valid
  },
};

export function setup() {
  const catalogue = loadCatalogue();
  if (CACHE === "warm") warmCache(catalogue);
  return catalogue;
}

export const handleSummary = summary("mixed");

export { browse };
export const cart = fillCart;
export const guest = guestOrder;
export const member = signedInOrder;
