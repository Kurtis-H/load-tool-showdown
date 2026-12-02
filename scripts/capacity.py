"""Per-step results of k6/capacity.js, and the highest rate that met the target.

python scripts/capacity.py results/capacity.csv
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

STEPS = [10, 20, 40, 60, 80, 100, 130, 160, 200]
HOLD = 20
P95_TARGET_MS = 200
ERROR_TARGET = 0.01


def main(path: str) -> int:
    durations: list[tuple[float, float]] = []
    failed: list[tuple[float, float]] = []
    with Path(path).open() as f:
        for r in csv.DictReader(f):
            if r["metric_name"] == "http_req_duration":
                durations.append((float(r["timestamp"]), float(r["metric_value"])))
            elif r["metric_name"] == "http_req_failed":
                failed.append((float(r["timestamp"]), float(r["metric_value"])))
    start = min(t for t, _ in durations)
    print("| Journeys/s | Requests/s | p95 ms | p99 ms | Errors | Meets target |")
    print("|---:|---:|---:|---:|---:|:-:|")
    best = None
    for i, rate in enumerate(STEPS):
        # Skip the first 3 s of each hold, while the rate settles.
        lo = start + i * (HOLD + 1) + 1 + 3
        hi = start + (i + 1) * (HOLD + 1)
        ms = sorted(v for t, v in durations if lo <= t < hi)
        errs = [v for t, v in failed if lo <= t < hi]
        if not ms:
            continue
        p95, p99 = ms[int(len(ms) * 0.95)], ms[int(len(ms) * 0.99)]
        err = sum(errs) / len(errs) if errs else 0.0
        ok = p95 < P95_TARGET_MS and err < ERROR_TARGET
        if ok and best is None or ok and best is not None and rate > best:
            best = rate
        print(f"| {rate} | {len(ms) / (hi - lo):.0f} | {p95:.1f} | {p99:.1f} | {err:.1%} | {'yes' if ok else 'no'} |")
    print(f"\nCapacity: {best} journeys a second meets p95 < {P95_TARGET_MS} ms and errors < {ERROR_TARGET:.0%}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
