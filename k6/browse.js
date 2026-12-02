// k6: the shared scenario as an OPEN model. A fixed number of journeys start
// every second whether or not earlier ones have finished, as real visitors do.
//   k6 run k6/browse.js --out csv=results/k6.csv
import http from "k6/http";
import { check } from "k6";

const BASE = __ENV.BASE_URL || "http://127.0.0.1:8000";
const RATE = Number(__ENV.RATE || 20); // journeys per second
const SECONDS = Number(__ENV.SECONDS || 60);

export const options = {
  scenarios: {
    browse: {
      executor: "constant-arrival-rate",
      rate: RATE,
      timeUnit: "1s",
      duration: `${SECONDS}s`,
      preAllocatedVUs: 20,
      maxVUs: 500, // enough that a stall can't stop new journeys from starting
    },
  },
  summaryTrendStats: ["count", "p(50)", "p(95)", "p(99)", "max"],
};

export default function () {
  const event = 1 + Math.floor(Math.random() * 30);
  check(http.get(`${BASE}/events?limit=20`, { tags: { name: "list events" } }), { "list 200": (r) => r.status === 200 });
  check(http.get(`${BASE}/events/${event}`, { tags: { name: "event" } }), { "event 200": (r) => r.status === 200 });
  check(http.get(`${BASE}/events/${event}/seats?status=available&limit=50`, { tags: { name: "seats" } }), {
    "seats 200": (r) => r.status === 200,
  });
}
