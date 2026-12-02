// k6 capacity test: raise the arrival rate step by step and find the highest
// rate the API sustains with p95 under 200 ms and errors under 1%.
//   k6 run k6/capacity.js --out csv=results/capacity.csv
//   python scripts/capacity.py results/capacity.csv
import http from "k6/http";

const BASE = __ENV.BASE_URL || "http://127.0.0.1:8000";
const STEPS = [10, 20, 40, 60, 80, 100, 130, 160, 200]; // journeys a second
const HOLD = Number(__ENV.STEP_SECONDS || 20);

export const options = {
  scenarios: {
    capacity: {
      executor: "ramping-arrival-rate",
      startRate: STEPS[0],
      timeUnit: "1s",
      preAllocatedVUs: 50,
      maxVUs: 600,
      // Jump to each step, then hold it: each hold is one measurement.
      stages: STEPS.flatMap((rate) => [
        { target: rate, duration: "1s" },
        { target: rate, duration: `${HOLD}s` },
      ]),
    },
  },
  summaryTrendStats: ["p(50)", "p(95)", "p(99)"],
};

export default function () {
  const event = 1 + Math.floor(Math.random() * 30);
  http.get(`${BASE}/events?limit=20`, { tags: { name: "list events" } });
  http.get(`${BASE}/events/${event}`, { tags: { name: "event" } });
  http.get(`${BASE}/events/${event}/seats?status=available&limit=50`, { tags: { name: "seats" } });
}
