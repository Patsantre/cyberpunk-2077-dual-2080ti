#!/usr/bin/env python3
"""Recalculate the public engine and packet measurements and check the published comparison."""
import argparse
import csv
import json
import math
from pathlib import Path
import re
from statistics import mean
import sys

from game_metrics import measure
from series import get_report
from stream_metrics import measure_timing, read_rows, scene_window


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check(actual, expected, name):
    if isinstance(expected, dict):
        if expected.keys() != actual.keys():
            raise ValueError(f"{name}: field names differ")
        for key in expected:
            check(actual[key], expected[key], f"{name}.{key}")
    elif isinstance(expected, list):
        if len(actual) != len(expected):
            raise ValueError(f"{name}: array sizes differ")
        for i, value in enumerate(expected):
            check(actual[i], value, f"{name}[{i}]")
    elif isinstance(expected, float):
        # Published percentiles are rounded to four decimals. Allow one rounding step.
        if not math.isclose(float(actual), expected, abs_tol=0.00011, rel_tol=1e-12):
            raise ValueError(f"{name}: got {actual}, expected {expected}")
    elif actual != expected:
        raise ValueError(f"{name}: got {actual!r}, expected {expected!r}")


def index_by_run(records):
    indexed = {record["run"]: record for record in records}
    if len(indexed) != len(records):
        raise ValueError("duplicate run ID")
    return indexed


def verify_engine(folder):
    measured = measure(folder)
    exported = read_json(folder / "engine.json")
    for key in ("official", "official_fps_recomputed", "csv_frames", "csv_seconds", "csv_fps",
                "csv_minus_official_seconds", "within_csv_rounding_of_official_duration",
                "gap_ms_p50_p95_p99_max", "one_percent_low_fps"):
        check(measured[key], exported[key], f"{folder.name}.{key}")
    check(measured["official_fps_recomputed"], measured["official"]["averageFps"],
          f"{folder.name}.official_fps_from_count_and_duration")


def verify_stream(folder, entry):
    result = read_json(folder / "stream.json")
    if result["layout"] not in ("native", "x2"):
        raise ValueError(f"{folder.name}: unknown timing layout")
    start, end = scene_window(folder / "events.json")
    check([start, end], result["window"], f"{folder.name}.window")
    rows = read_rows(folder / "frames.rows", result["layout"])
    for key, value in measure_timing(rows, start, end, result["layout"]).items():
        check(value, result[key], f"{folder.name}.{key}")
    packets = len(rows)
    byte_count = int(rows[:, 7].sum())
    for actual, expected, field in (
        (packets, result["full_clip_verified_frames"], "full_clip_verified_frames"),
        (packets, entry["decoded_frames"], "decoded_frames"),
        (byte_count, result["clip_bytes"], "clip_bytes"),
        (byte_count, entry["bytes"], "manifest_bytes"),
        (result["clip_sha256"], entry["sha256"], "manifest_sha256"),
        ([result["stream"]["width"], result["stream"]["height"]], entry["output_pixels"], "output_pixels"),
    ):
        check(actual, expected, f"{folder.name}.{field}")
    if not re.fullmatch("[0-9a-f]{64}", entry["sha256"]):
        raise ValueError(f"{folder.name}: malformed SHA-256")
    return packets, byte_count


def verify(data):
    with (data / "series.csv").open(newline="") as fp:
        summary = index_by_run(list(csv.DictReader(fp)))
    manifest = read_json(data / "recordings-manifest.json")
    recordings = index_by_run(manifest["recordings"])
    runs = data / "runs"
    if set(summary) != {p.parent.name for p in runs.glob("*/frames.csv")} or len(summary) != 37:
        raise ValueError("the 37 published CDPR summaries and frame-time files must match by run")
    if set(recordings) != {p.parent.name for p in runs.glob("*/frames.rows")} or len(recordings) != 17:
        raise ValueError("the 17 manifest entries and encoder timing files must match by run")
    frames = byte_count = 0
    for label, csv_row in sorted(summary.items()):
        folder = runs / label
        verify_engine(folder)
        if label in recordings:
            count, size = verify_stream(folder, recordings[label])
            frames += count
            byte_count += size
        calculated = get_report(folder, data / "gpu.csv")
        for key, expected in calculated.items():
            field = csv_row[key]
            if isinstance(expected, float):
                check(float(field), expected, f"{label}.series.{key}")
            else:
                check(field, "" if expected is None else str(expected), f"{label}.series.{key}")
        if any(csv_row[k] for k in csv_row.keys() - calculated.keys()):
            raise ValueError(f"{label}: unexpected non-empty columns in series.csv")
    check(len(recordings), manifest["count"], "recording_count")
    check(byte_count, manifest["bytes_total"], "recording_total_bytes")
    print(f"Verified {len(summary)} CDPR runs, {len(recordings)} timing logs, {frames:,} packets, {byte_count:,} encoded bytes.")
    print("Published decoded-image estimates at a one-level luma threshold (updates/s):")
    for label, prefix in (("1440p", "fg"), ("2160p", "uhd-fg")):
        single = [float(summary[f"{prefix}-a{i}"]["decoded_changed_mae1_fps"]) for i in (1, 2)]
        dual = [float(summary[f"{prefix}-b{i}"]["decoded_changed_mae1_fps"]) for i in (1, 2)]
        gain = 100 * (mean(dual) / mean(single) - 1)
        print(f"  {label}: GPU0 {min(single):.2f}–{max(single):.2f}, GPU1 via NVLink {min(dual):.2f}–{max(dual):.2f}, mean change {gain:+.1f}%")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=Path(__file__).resolve().parents[1] / "data")
    try:
        verify(p.parse_args().data)
    except (ValueError, OSError, KeyError) as exc:
        sys.exit(f"Verification failed: {exc}")
