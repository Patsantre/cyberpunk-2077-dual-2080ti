#!/usr/bin/env python3
"""Check an original Cyberpunk benchmarkResults folder and report engine timings."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

import numpy as np


def measure(run):
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8-sig"))["Data"]
    with (run / "frames.csv").open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, skipinitialspace=True)
        samples = []
        for expected_index, row in enumerate(reader):
            if int(row["Frame index"]) != expected_index:
                raise ValueError(f"missing frame at index {expected_index}")
            samples.append(float(row["Frame time (ms)"]))
    dt = np.asarray(samples)
    if len(dt) < 2 or not np.isfinite(dt).all() or (dt <= 0).any():
        raise ValueError("invalid engine frame intervals")
    frames = int(summary["frameNumber"])
    if frames != len(dt):
        raise ValueError(f"summary lists {frames} frames, CSV lists {len(dt)}")
    seconds = float(summary["time"])
    if seconds <= 0:
        raise ValueError("invalid official duration")
    times = np.cumsum(dt) / 1000
    # frames.csv stores two decimal places in ms; retain the discrepancy explicitly.
    rounding_budget_s = len(dt) * 0.005 / 1000 + 0.001
    long_indices = np.flatnonzero(dt >= 250)
    worst = np.argsort(-dt)[:5]
    result = {
        "run": run.name, "official": {k: summary.get(k) for k in ("averageFps", "minFps", "maxFps",
                                                                   "time", "frameNumber")},
        "settings": {k: v for k, v in summary.items() if k not in
                     ("averageFps", "minFps", "maxFps", "time", "frameNumber")},
        "csv_frames": len(dt), "csv_seconds": round(float(times[-1]), 6),
        "csv_minus_official_seconds": round(float(times[-1]-seconds), 6),
        "within_csv_rounding_of_official_duration": abs(times[-1]-seconds) <= rounding_budget_s,
        "official_fps_recomputed": round(frames / seconds, 4),
        "csv_fps": round(1000 / float(dt.mean()), 4),
        "gap_ms_p50_p95_p99_max": [round(float(v), 4) for v in np.percentile(dt, [50, 95, 99, 100])],
        "one_percent_low_fps": (round(1000 / float(np.sort(dt)[-math.ceil(len(dt) * .01):].mean()), 4)
                                if len(dt) >= 100 else None),
        "frame_counts_above_ms": {str(k): int((dt > k).sum()) for k in (25, 33.33, 50, 100, 250, 1000)},
        "slowest_frames": [{"index": int(i), "ms": float(dt[i]),
                             "seconds_from_start_when_frame_ended": round(float(times[i]), 4)}
                            for i in worst],
        "intervals_250ms_or_longer": len(long_indices),
    }
    # Convert numpy.bool_ explicitly for JSON encoding on every supported NumPy version.
    result["within_csv_rounding_of_official_duration"] = bool(result["within_csv_rounding_of_official_duration"])
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", type=Path)
    try:
        print(json.dumps(measure(p.parse_args().run), ensure_ascii=False, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(str(exc))
