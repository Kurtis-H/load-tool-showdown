"""Percentiles for every tool, computed the same way from each one's raw results.

Each tool reports percentiles its own way (Gatling and JMeter by default round or
bucket them), so this reads every request's duration from the raw output and
computes the same numbers for all of them.

    python scripts/compare.py results/
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path


def pct(values: list[float], p: float) -> float:
    values = sorted(values)
    if not values:
        return float("nan")
    k = (len(values) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def k6(path: Path) -> list[float]:
    with path.open() as f:
        return [float(r["metric_value"]) for r in csv.DictReader(f) if r["metric_name"] == "http_req_duration"]


def locust(path: Path) -> list[float]:
    with path.open() as f:
        return [float(r["ms"]) for r in csv.DictReader(f)]


def jmeter(path: Path) -> list[float]:
    with path.open() as f:
        return [float(r["elapsed"]) for r in csv.DictReader(f)]


def gatling(path: Path) -> dict:
    """Gatling's own summary (js/stats.json): its raw log is binary since 3.11."""
    stats = json.loads(path.read_text())["stats"]
    return {
        "requests": stats["numberOfRequests"]["total"],
        "p50": stats["percentiles1"]["total"],
        "p95": stats["percentiles3"]["total"],
        "p99": stats["percentiles4"]["total"],
        "max": stats["maxResponseTime"]["total"],
        "over_1s": stats["group3"]["count"] + stats["group4"]["count"],  # 1,200 ms and up, and failed
    }


READERS = {"k6": k6, "locust": locust, "jmeter": jmeter}


def main(folder: str) -> int:
    rows = []
    for path in sorted(Path(folder).glob("gatling-*.json")):
        rows.append({"tool": "gatling", "run": path.stem.split("-", 1)[1], **gatling(path)})
    for path in sorted(Path(folder).glob("*-*.csv")):
        tool, run = path.stem.split("-", 1)
        if tool not in READERS:
            continue
        ms = READERS[tool](path)
        rows.append(
            {
                "tool": tool,
                "run": run,
                "requests": len(ms),
                "p50": round(pct(ms, 50), 1),
                "p95": round(pct(ms, 95), 1),
                "p99": round(pct(ms, 99), 1),
                "max": round(max(ms), 1) if ms else None,
                "over_1s": sum(1 for m in ms if m > 1000),
            }
        )
    print("| Tool | Run | Requests | p50 ms | p95 ms | p99 ms | max ms | over 1 s |")
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    for r in rows:
        cells = [r[k] for k in ("tool", "run", "requests", "p50", "p95", "p99", "max", "over_1s")]
        print("| " + " | ".join(str(c) for c in cells) + " |")
    Path(folder, "summary.json").write_text(json.dumps(rows, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "results"))
