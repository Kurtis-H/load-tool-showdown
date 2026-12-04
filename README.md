# load-tool-showdown

One load scenario, four tools, the same API: [k6](k6/browse.js), [Locust](locust/locustfile.py), [Gatling](gatling/src/test/java/booking/BrowseSimulation.java) and [JMeter](jmeter/browse.jmx), each run against the booking API from [api-performance-lab](https://github.com/Kurtis-H/api-performance-lab).

The point isn't which tool is fastest. It's what each one **reports** for the same traffic, and where the numbers can mislead:

- **Arrival pattern matters as much as rate.** At the same 20 journeys a second, the API answered in 4 ms with arrivals spread out and 60 ms with arrivals in synchronized bursts.
- **Coordinated omission.** When the API freezes for 3 seconds, the open-model tools (k6, Gatling) record what visitors would have waited. The closed-model ones (Locust, JMeter) record far fewer slow requests, because their users stop sending while they wait.
- **A capacity plan.** The arrival rate rises step by step until the API stops meeting its target.

## The scenario

A visitor lists events, opens one, and reads its available seats: three requests, read-only, so every tool sees the same data. 20 journeys a second (60 requests a second) for 60 seconds, which the API handles easily.

| Tool | Model | How it makes 20 journeys a second |
|---|---|---|
| k6 | open | `constant-arrival-rate`: a new journey every 50 ms, whatever earlier ones are doing |
| Gatling | open | `constantUsersPerSec(20).randomized()`: 20 new users a second, at random moments |
| Locust | closed | 20 users, each waiting 0.5 to 1.5 s between journeys |
| JMeter | closed | 20 threads, with a Precise Throughput Timer spreading 20 journeys a second across them |

Every tool's percentiles are computed the same way by [`scripts/compare.py`](scripts/compare.py), from each request's duration in its raw output. Gatling's own log is binary, so its simulation records each response time and writes a plain CSV, as the Locust file does.

## Finding 1: the arrival pattern changed the result 15 times over

The first Locust run reported a 57 ms median where k6 reported 3.7 ms, against the same API at the same rate. The cause wasn't Locust:

| Run (20 journeys a second) | Arrivals | p50 | p95 | p99 |
|---|---|---:|---:|---:|
| k6, open model | spread evenly | 3.7 ms | 6.1 ms | 8.0 ms |
| k6, 20 closed users, paced to 1 a second | in lockstep: 20 at once, every second | 68 ms | 154 ms | 194 ms |
| Locust, 20 users, `constant_pacing(1)` | in lockstep | 57 ms | 88 ms | 130 ms |
| Locust, 20 users, `between(0.5, 1.5)` | at random | 5 ms | 13 ms | 51 ms |

Users that start together with a fixed pace stay in step, so the API got 20 journeys at the same instant every second, and they queued. k6 behaved exactly the same way when set up like that. Real visitors don't arrive in lockstep, so the scenario now uses random waits in Locust and randomized arrivals in Gatling. The lesson for any load test: match the arrival pattern you expect, not only the rate.

## Finding 2: coordinated omission

`scripts/stall.sh` freezes the API process (`SIGSTOP`) for 3 seconds, 20 seconds into a run: a garbage-collection pause, a VM migration, a noisy neighbour.

Measured locally, 60 s at 20 journeys a second:

| Tool | Run | Requests | p50 | p95 | p99 | max | over 1 s |
|---|---|---:|---:|---:|---:|---:|---:|
| k6 | steady | 3,603 | 3.6 ms | 5.5 ms | 7.1 ms | 13 ms | 0 |
| k6 | 3 s stall | 3,531 | 3.6 ms | 7.1 ms | **581 ms** | 3,062 ms | **31** |
| Locust | steady | 3,394 | 5.0 ms | 11.6 ms | 59.8 ms | 89 ms | 0 |
| Locust | 3 s stall | 3,389 | 5.4 ms | 15.2 ms | **91 ms** | 3,018 ms | **20** |

During the freeze about 60 journeys should have started. k6 started them: they queued, and each one's wait shows in its numbers, pushing p99 to 581 ms. Locust's 20 users each had one request stuck, and sent nothing else until it came back. The other visitors who would have arrived never existed, and p99 barely moved. Both tools saw the same outage; only one of them reports it.

All four tools in CI (a GitHub runner, one run, 60 s at 20 journeys a second):

| Tool | Model | Steady p99 | Stall p99 | Stall: over 1 s |
|---|---|---:|---:|---:|
| Gatling | open | 7 ms | **1,269 ms** | **45** |
| k6 | open | 4.1 ms | **567 ms** | **31** |
| JMeter | closed | 41 ms | 79 ms | 20 |
| Locust | closed | 55 ms | 47 ms | 20 |

The same split shows up with all four tools. The open-model tools report the outage in their p99. The closed-model tools' p99 barely moves (Locust's was even lower than its steady run's), and they count only the 20 requests that were stuck when the freeze began, one per user. Every tool's max is about 3 seconds, so all four saw the freeze; the difference is how many visitors' waits they recorded.

Closed-model tools aren't wrong; they answer a different question ("how fast is it for these 20 users?"). For "what do visitors experience?", an open model, or a closed one corrected for coordinated omission, gives the honest answer.

## Finding 3: capacity

[`k6/capacity.js`](k6/capacity.js) raises the arrival rate in steps and holds each for 20 s; [`scripts/capacity.py`](scripts/capacity.py) reads each step. Target: p95 under 200 ms and errors under 1%. Locally (2 CPUs, the API, Postgres and the load tool on one machine):

| Journeys/s | Requests/s | p95 | p99 | Meets target |
|---:|---:|---:|---:|:-:|
| 10 | 30 | 6.7 ms | 7.6 ms | yes |
| 40 | 120 | 5.9 ms | 7.0 ms | yes |
| 60 | 180 | 4.9 ms | 6.9 ms | yes |
| 80 | 240 | 53.8 ms | 89.6 ms | yes |
| 100 | 274 | 535 ms | 631 ms | no |
| 130 | 262 | 2,523 ms | 2,619 ms | no |
| 200 | 252 | 2,957 ms | 3,040 ms | no |

**Capacity: 80 journeys a second.** Past that, throughput stops rising (about 270 requests a second) and every extra visitor only adds waiting. That plateau, not the latency, is the sign of the limit.

CI measures its own runner on every run. On the GitHub runner, the limit was **130 journeys a second**. At 160, requests per second rose only from 391 to 422 while p95 jumped from 9 ms to 551 ms; at 200, throughput fell to 378. Capacity is a property of the machine, not just the code, so a capacity number means little without the hardware it was measured on.

## Run it

```bash
# api-performance-lab, Postgres running:
python -m app.seed --events 30 --seats 40 --users 60 --demo-keys
RATE_LIMIT_PER_MINUTE=0 uvicorn app.main:app --port 8000 &
export API_PID=$!

k6 run k6/browse.js --out csv=results/k6-steady.csv
RAW_CSV=results/locust-steady.csv locust -f locust/locustfile.py --headless -u 20 -r 20 -t 60s --host http://127.0.0.1:8000
jmeter -n -t jmeter/browse.jmx -l results/jmeter-steady.csv
(cd gatling && mvn gatling:test)

scripts/stall.sh & k6 run k6/browse.js --out csv=results/k6-stall.csv   # with the 3 s freeze
python scripts/compare.py results
```

## Limits

- The load tool, the API and Postgres share one machine, so the tool competes with what it measures. A real test runs the load from elsewhere.
- One API process. The capacity found is that process's, not a cluster's.
- JMeter is downloaded from Apache in CI and checked against the SHA-512 published beside it, which catches a corrupted download but isn't a hash pinned in this repo.
