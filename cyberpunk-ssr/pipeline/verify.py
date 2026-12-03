"""Recalculate the published 4K benchmark and the SSR-only scaling models. Python 3."""

import csv
import json
from collections import defaultdict
from math import ceil, floor, isclose, isfinite
from pathlib import Path
from statistics import mean

DATA = Path(__file__).resolve().parent


def rows(name):
    with (DATA / name).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def stats(frames, seconds):
    ordered = sorted(frames)
    index = (len(ordered) - 1) * 0.95
    p95 = ordered[floor(index)] + (index % 1) * (
        ordered[ceil(index)] - ordered[floor(index)]
    )
    return len(frames) / seconds, p95, 1000 / mean(ordered[-ceil(0.01 * len(frames)) :])


def main():
    runs = rows("runs.csv")
    frames = defaultdict(list)
    for row in rows("frames.csv"):
        values = frames[row["run"]]
        value = float(row["ms"])
        if int(row["frame"]) != len(values) or not isfinite(value) or value <= 0:
            raise ValueError(f"Invalid frame in {row['run']}")
        values.append(value)
    if (
        set(frames) != {r["run"] for r in runs}
        or len({r["settings_sha256"] for r in runs}) != 1
    ):
        raise ValueError("Frame files and settings do not match")

    groups = defaultdict(list)
    energy = defaultdict(float)
    print("run                            frames      FPS      p95 ms    1% low")
    for run in runs:
        key = run["run"]
        values, seconds = frames[key], float(run["duration_s"])
        fps, p95, low = stats(values, seconds)
        if (
            int(run["frames"]) != len(values)
            or not isclose(fps, float(run["reported_fps"]), abs_tol=0.001)
            or abs(sum(values) / 1000 - seconds) > 0.25
        ):
            raise ValueError(f"Invalid CDPR summary in {key}")
        print(f"{key:30s} {len(values):6d} {fps:8.3f} {p95:11.2f} {low:9.2f}")
        if run["comparison"]:
            groups[run["comparison"]].append((values, seconds))
            energy[run["comparison"]] += float(run["two_boards_j"])

    scores = {}
    print("\npooled clean comparison          FPS      p95 ms    1% low    J/frame")
    for group, observations in sorted(groups.items()):
        values = [x for sample, _ in observations for x in sample]
        scores[group], p95, low = stats(
            values, sum(seconds for _, seconds in observations)
        )
        print(
            f"{group:30s} {scores[group]:7.3f} {p95:11.2f} {low:9.2f} {energy[group] / len(values):10.2f}"
        )
    for control in ("stock", "single", "previous-split"):
        gain = 100 * (scores["optimized-split"] / scores[control] - 1)
        print(f"optimized vs {control}: {gain:+.2f}%")

    samples = rows("native.csv")
    frame = [float(r["frame_ms"]) for r in samples]
    first = [float(r["first_ms"]) for r in samples]
    second = [float(r["second_ms"]) for r in samples]
    if min(t - a - b for t, a, b in zip(frame, first, second)) < 0:
        raise ValueError("Native SSR passes overlap the next frame")
    fixed = mean(t - min(a, b) for t, a, b in zip(frame, first, second))
    balanced = mean(t - (a + b) / 2 for t, a, b in zip(frame, first, second))
    print(
        f"\n{len(frame)} native intervals: frame {mean(frame):.3f}, A {mean(first):.3f}, B {mean(second):.3f} ms"
    )
    print(
        f"zero-cost model, fixed lists: {1000 / fixed:.3f} FPS; perfect SSR balance: {1000 / balanced:.3f} FPS"
    )

    checks = json.loads((DATA / "correctness.json").read_text(encoding="utf-8"))
    for check in checks["live_restore"]:
        if (
            check["pre_to_reference_changed_pixels"] <= 0
            or check["groups_x"] <= 0
            or check["color_different"]
            or check["mask_different"]
            or check["pixels"] != 3840 * 2160
        ):
            raise ValueError("Real merge did not restore the reference")
    if len(checks["live_restore"]) < 3:
        raise ValueError("Missing live comparisons")
    valid = checks["live_restore"]
    print(
        f"{len(valid)} live merges: {sum(x['pixels'] for x in valid) * 5:,} bytes matched."
    )
    print(
        f"Native second pass changed {sum(x['pre_to_reference_changed_pixels'] for x in valid):,} pixels, "
        f"{sum(x['pre_to_reference_changed_bytes'] for x in valid):,} bytes."
    )
    transfers = json.loads((DATA / "replay.json").read_text(encoding="utf-8"))[
        "transfer_bytes_per_frame"
    ]
    for mode, payload in transfers.items():
        total = payload["input"] + payload["output"]
        print(f"{mode} peer payload: {total:,} bytes/frame")


if __name__ == "__main__":
    main()
