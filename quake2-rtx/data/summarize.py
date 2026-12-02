#!/usr/bin/env python3
"""Rebuild summary.csv from the three measurement tables (Python 3.9+, standard library)."""
import csv
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean, median, quantiles

ROOT = Path(__file__).resolve().parent
CAPTURE_END_FRAMES = {120, 121, 320, 321}


def table(name):
    with (ROOT / name).open(newline="") as source:
        return list(csv.DictReader(source))


def by_run(name):
    groups = defaultdict(list)
    for record in table(name):
        groups[record["run"]].append(record)
    return groups


def run_stats(info, timings, samples):
    durations = {int(r["ending_frame"]): int(r["interval_ns"]) for r in timings}
    if sorted(durations) != list(range(2, int(info["frames"]) + 1)) or min(durations.values()) <= 0:
        raise ValueError(f"Missing or invalid frame intervals in run {info['run']}")

    warm = [durations[i] / 1_000_000 for i in range(61, 631) if i not in CAPTURE_END_FRAMES]
    window_ms = sum(durations[i] for i in range(61, 631)) / 1_000_000
    board_power, activity, peak_temperature = [], [], []
    for gpu in ("0", "1"):
        all_samples = [r for r in samples if r["gpu"] == gpu]
        if not all_samples or any(float(r["enforced_limit_w"]) != int(info["limit_w"]) for r in all_samples):
            raise ValueError(f"Unexpected board power limit in run {info['run']}, GPU {gpu}")
        window = [r for r in all_samples if 0 <= float(r["ms_from_frame_60"]) <= window_ms]
        board_power.append(mean(float(r["board_power_w"]) for r in window))
        activity.append(mean(float(r["utilization_pct"]) for r in window))
        peak_temperature.append(max(int(r["temperature_c"]) for r in all_samples))
    return {
        "intervals_ms": warm,
        "warm_fps": len(warm) * 1000 / sum(warm),
        "full_fps": float(info["full_fps"]),
        "board_power": board_power,
        "activity": activity,
        "peak_temperature": peak_temperature,
    }


def main():
    frames = by_run("frame-times.csv")
    samples = by_run("gpu-telemetry.csv")
    groups = defaultdict(list)
    for r in table("runs.csv"):
        key = (r["width"], r["height"], r["limit_w"], r["mode"])
        groups[key].append(run_stats(r, frames[r["run"]], samples[r["run"]]))

    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow([
        "width", "height", "limit_w", "mode", "repetitions", "warm_fps", "full_fps",
        "median_frame_ms", "p95_frame_ms", "gpu0_w", "gpu1_w", "both_boards_w",
        "gpu0_util_pct", "gpu1_util_pct", "gpu0_peak_c", "gpu1_peak_c",
    ])
    for key, runs in groups.items():
        times = [dt for r in runs for dt in r["intervals_ms"]]
        watts = [mean(r["board_power"][i] for r in runs) for i in (0, 1)]
        activity = [mean(r["activity"][i] for r in runs) for i in (0, 1)]
        peaks = [max(r["peak_temperature"][i] for r in runs) for i in (0, 1)]
        metrics = [
            mean(r["warm_fps"] for r in runs), mean(r["full_fps"] for r in runs),
            median(times), quantiles(times, n=100, method="inclusive")[94],
            *watts, sum(watts), *activity,
        ]
        writer.writerow([*key, len(runs), *(f"{v:.2f}" for v in metrics), *peaks])


if __name__ == "__main__":
    main()
