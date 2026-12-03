"""Recalculate the Cyberpunk SSR benchmark using only the Python standard library."""
import csv
from collections import defaultdict
from math import ceil, isclose, isfinite
from pathlib import Path
from statistics import mean, median, quantiles


DATA = Path(__file__).resolve().parent


def read_rows(name, delimiter=","):
    with (DATA / name).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source, delimiter=delimiter))


def main():
    runs = read_rows("runs.csv")
    frames = defaultdict(list)
    for row in read_rows("frame-times.csv"):
        series = frames[row["run"]]
        value = float(row["frame_time_ms"])
        if int(row["frame_index"]) != len(series) or not isfinite(value) or value <= 0:
            raise ValueError(f"Invalid frame in {row['run']}")
        series.append(value)

    power = defaultdict(list)
    for row in read_rows("gpu-samples.csv"):
        samples = power[row["run"], int(row["gpu"])]
        if int(row["sample_index"]) != len(samples):
            raise ValueError(f"Missing telemetry sample in {row['run']}")
        samples.append(float(row["power_w"]))

    if set(frames) != {r["run"] for r in runs} or len({r["settings_sha256"] for r in runs}) != 1:
        raise ValueError("The runs and settings must match")
    totals = defaultdict(list)
    print("run              FPS  median ms    p95 ms  1% low FPS  median W (GPU0/GPU1)")
    for run in runs:
        name = run["run"]
        times = sorted(frames[name])
        count = int(run["frame_count"])
        seconds = float(run["duration_s"])
        fps = count / seconds
        if count != len(times) or not isclose(fps, float(run["game_average_fps"]), abs_tol=0.0001):
            raise ValueError(f"Frame count or engine average disagrees in {name}")
        p95 = quantiles(times, n=100, method="inclusive")[94]
        low = 1000 / mean(times[-ceil(count * .01):])
        watts = [median(power[name, gpu]) for gpu in (0, 1)]
        print(f"{name:14} {fps:5.2f} {median(times):10.2f} {p95:9.2f} {low:11.2f}"
              f"  {watts[0]:.2f} / {watts[1]:.2f}")
        totals[run["mode"]].append((count, seconds))

    pooled = {}
    for mode, observations in totals.items():
        counts, seconds = zip(*observations)
        pooled[mode] = sum(counts) / sum(seconds)
    for mode in ("stock", "patched-single"):
        gain = 100 * (pooled["split"] / pooled[mode] - 1)
        print(f"split vs {mode}: {pooled['split']:.4f} vs {pooled[mode]:.4f} FPS ({gain:+.2f}%)")

    checks = read_rows("merge-checks.tsv", delimiter="\t")
    checked_bytes = 0
    for check in checks:
        if any(int(check[field]) for field in ("vk_result", "color_different", "mask_different")):
            raise ValueError(f"Merge verification failed at sequence {check['sequence']}")
        if any(int(check[field]) <= 0 for field in ("groups_x", "groups_y", "groups_z")):
            raise ValueError(f"Empty dispatch at sequence {check['sequence']}")
        pixels = int(check["pixels"])
        if pixels != 3840 * 2160:
            raise ValueError(f"Incomplete image at sequence {check['sequence']}")
        checked_bytes += pixels * (4 + 1)  # packed RG11B10 color and R8 mask
    if len(checks) != 3:
        raise ValueError("Expected three live comparisons")
    print(f"Full reflection textures: {len(checks)} comparisons, {checked_bytes:,} bytes matched")


if __name__ == "__main__":
    main()
