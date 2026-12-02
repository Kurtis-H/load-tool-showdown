"""Locust: the shared scenario as a CLOSED model, which is how Locust works.

Each simulated user runs one journey, waits, then runs the next. While the API
is slow, a user is stuck waiting on its request and sends nothing else, so the
requests a real visitor would have made during that time never happen.

    locust -f locust/locustfile.py --headless -u 20 -r 20 -t 60s --host http://127.0.0.1:8000
"""

import csv
import os
import random
import time

from locust import HttpUser, between, events, task

RAW = os.environ.get("RAW_CSV", "results/locust-raw.csv")
_out = None


@events.test_start.add_listener
def _open(**_kwargs) -> None:
    global _out
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    _out = csv.writer(open(RAW, "w", newline=""))  # noqa: SIM115 - closed at exit with the process
    _out.writerow(["timestamp", "name", "ms", "ok"])


@events.request.add_listener
def _record(name, response_time, exception, **_kwargs) -> None:
    # Every request, for percentiles computed the same way for every tool.
    if _out is not None:
        _out.writerow([time.time(), name, round(response_time, 3), exception is None])


class Visitor(HttpUser):
    # About one journey a second per user, at random moments: 20 users make about
    # the same 20 journeys a second as the other tools. Not constant_pacing(1):
    # users started together then stay in lockstep, and 20 journeys arriving at
    # once measured 15 times slower than the same 20 spread out (see README).
    wait_time = between(0.5, 1.5)

    @task
    def browse(self) -> None:
        event = random.randint(1, 30)  # noqa: S311 - load test data, not security
        self.client.get("/events?limit=20", name="list events")
        self.client.get(f"/events/{event}", name="event")
        self.client.get(f"/events/{event}/seats?status=available&limit=50", name="seats")
