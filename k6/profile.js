// Stress, spike and soak: the same traffic mix, with a total rate that changes over time.
//
//   PROFILE      stress, spike, soak or capacity (used by scripts/experiments.py)
//   SOAK_MINUTES length of the soak (default 120), measured in ten equal parts
//
// These runs are meant to find where things go wrong, so slow or failed requests do not fail
// them. Use `python scripts/load.py <profile>`, which also reads the monitoring for each step.
import exec from "k6/execution";
import { loadCatalogue, warmCache } from "./lib/data.js";
import { browse, fillCart, guestOrder, signedInOrder } from "./lib/journeys.js";
import { MIX, perSecond, rateFor } from "./lib/mix.js";
import { stepSummary, stepThresholds, TREND_STATS } from "./lib/report.js";

const NORMAL = 1200; // the baseline load, journeys per minute
const step = (label, perMinute, ramp, hold) => ({ label, perMinute, ramp, hold });

function soakSteps(minutes) {
  const part = Math.round((minutes * 60) / 10);
  return Array.from({ length: 10 }, (_, i) =>
    step(`part-${String(i + 1).padStart(2, "0")}`, NORMAL, 0, part),
  );
}

const PROFILES = {
  stress: [
    ...[1200, 2400, 3000, 3600, 4200, 4800, 6000].map((r) => step(`${r}`, r, 15, 105)),
    step("recovery", NORMAL, 15, 165),
  ],
  spike: [
    step("before", NORMAL, 0, 120),
    step("peak", 6000, 10, 60),
    step("after-0-30s", NORMAL, 10, 30),
    step("after-30-60s", NORMAL, 0, 30),
    step("after-60-90s", NORMAL, 0, 30),
    step("after-90-210s", NORMAL, 0, 120),
  ],
  soak: soakSteps(Number(__ENV.SOAK_MINUTES ?? 120)),
  // Short: the normal load, then more than the application can take.
  capacity: [
    step("warmup", NORMAL, 0, 30),
    step("normal", NORMAL, 0, 60),
    step("overload", 4800, 15, 90),
  ],
};

const PROFILE = __ENV.PROFILE;
const STEPS = PROFILES[PROFILE];
if (!STEPS) throw new Error(`PROFILE must be one of ${Object.keys(PROFILES)}, not ${PROFILE}`);

// When each step starts, in seconds from the start of the load.
let elapsed = 0;
const TIMELINE = STEPS.map((s) => {
  const entry = { ...s, rampStart: elapsed, holdStart: elapsed + s.ramp };
  elapsed += s.ramp + s.hold;
  entry.end = elapsed;
  return entry;
});
const PEAK = Math.max(...STEPS.map((s) => s.perMinute));

function scenario(name) {
  const stages = STEPS.flatMap((s) => {
    const target = rateFor(name, s.perMinute);
    // A ramp of 0 means "jump": k6 needs the previous stage to end at the new rate.
    return [
      { target, duration: `${s.ramp}s` },
      { target, duration: `${s.hold}s` },
    ];
  });
  // Enough users for journeys of about 6 seconds at the peak; up to double when responses slow.
  const vus = Math.ceil(perSecond(name, PEAK) * 6) + 5;
  return {
    executor: "ramping-arrival-rate",
    exec: name,
    startRate: rateFor(name, STEPS[0].perMinute),
    timeUnit: "100m",
    stages,
    preAllocatedVUs: vus,
    maxVUs: vus * 2,
  };
}

export const options = {
  setupTimeout: "3m",
  summaryTrendStats: TREND_STATS,
  scenarios: Object.fromEntries(Object.keys(MIX).map((name) => [name, scenario(name)])),
  thresholds: stepThresholds(STEPS.map((s) => s.label)),
};

export function setup() {
  const catalogue = loadCatalogue();
  warmCache(catalogue);
  return { catalogue, startedAt: Date.now() };
}

// Marks the requests of a journey with the step it started in. Ramps are marked apart, so a
// step's numbers come only from the time its rate was steady.
function inStep(journey) {
  return (data) => {
    const seconds = (Date.now() - data.startedAt) / 1000;
    const current = TIMELINE.find((s) => seconds < s.end) ?? TIMELINE[TIMELINE.length - 1];
    exec.vu.metrics.tags.step = seconds < current.holdStart ? "ramp" : current.label;
    journey(data.catalogue);
  };
}

export const handleSummary = stepSummary(PROFILE, TIMELINE);

const wrapped = {
  browse: inStep(browse),
  cart: inStep(fillCart),
  guest: inStep(guestOrder),
  member: inStep(signedInOrder),
};
export const { cart, guest, member } = wrapped;
const browseStep = wrapped.browse;
export { browseStep as browse };
