import argparse
import math
import statistics
import time
from urllib.request import urlopen


def percentile(samples: list[float], value: float) -> float:
    ordered = sorted(samples)
    index = max(0, math.ceil(value * len(ordered)) - 1)
    return ordered[index]


def measure(url: str, warmups: int, count: int) -> list[float]:
    for _ in range(warmups):
        with urlopen(url, timeout=10) as response:
            response.read()

    durations = []
    for _ in range(count):
        started = time.perf_counter()
        with urlopen(url, timeout=10) as response:
            response.read()
        durations.append((time.perf_counter() - started) * 1000)
    return durations


def main():
    parser = argparse.ArgumentParser(
        description="Measure sequential latency for a non-AI HTTP endpoint."
    )
    parser.add_argument(
        "--url",
        default="http://127.0.0.1:8000/health/database",
    )
    parser.add_argument("--warmups", type=int, default=10)
    parser.add_argument("--count", type=int, default=100)
    args = parser.parse_args()
    if args.warmups < 0 or args.count < 1:
        parser.error("warmups must be non-negative and count must be positive")

    durations = measure(args.url, args.warmups, args.count)
    print(f"URL: {args.url}")
    print(f"Samples: {len(durations)} (after {args.warmups} warmups)")
    print(f"Mean: {statistics.mean(durations):.2f} ms")
    print(f"P95: {percentile(durations, 0.95):.2f} ms")
    print(f"Maximum: {max(durations):.2f} ms")


if __name__ == "__main__":
    main()
