#!/usr/bin/env python3
"""Build a compact per-run table from copied game and stream reports."""
import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np


def telemetry_by_window(path, start, end):
    groups = defaultdict(list)
    with path.open() as f:
        for row in csv.DictReader(f, skipinitialspace=True):
            # A snapshot of the active collector can end between writes.
            if any(value is None for value in row.values()) or not row.get("temperature.gpu", "").strip():
                continue
            # nvidia-smi timestamps in this dataset use UTC+03:00.
            stamp = datetime.strptime(row["timestamp"], "%Y/%m/%d %H:%M:%S.%f")
            stamp = stamp.replace(tzinfo=timezone(timedelta(hours=3))).timestamp()
            if start <= stamp < end:
                groups[int(row["index"])].append(row)
    gpu = {}
    for idx in (0, 1):
        samples = groups[idx]
        gpu[f"gpu{idx}_samples"] = len(samples)
        for column, name in [("utilization.gpu [%]", "core_pct"),
                             ("utilization.encoder [%]", "nvenc_pct"),
                             ("power.draw [W]", "watts")]:
            values = [float(r[column]) for r in samples if r[column] not in ("", "[N/A]", "N/A")]
            gpu[f"gpu{idx}_{name}_mean"] = round(float(np.mean(values)), 2) if values else None
    return gpu


def get_report(run, telemetry):
    engine = json.loads((run / "engine.json").read_text())
    summary = engine["official"]
    csv_source = json.loads((run / "events.json").read_text()) if (run / "events.json").exists() else []
    events = {row["event"]: row for row in csv_source}
    stream_path = run / "stream.json"
    stream = json.loads(stream_path.read_text()) if stream_path.exists() else None
    settings = engine["settings"]
    pipeline = None
    capture_log = run / "stream.log"
    if capture_log.exists():
        pipeline = next((line for line in capture_log.read_text().splitlines()
                         if line.startswith(("READY mode=", "ROUTE capture="))), None)
    role = "measurement"
    if run.name == "hw_check":
        role = "hardware counter check"
    elif run.name.startswith("res-") and not run.name.startswith("res-vp-"):
        role = "windowed resolution diagnostic"
    fields = {
        "run": run.name, "role": role,
        "cdpr_resolution": f"{settings['renderWidth']}x{settings['renderHeight']}",
        "cdpr_cap": settings.get("fpsClamp"), "verified_stream": stream is not None, "capture_route": pipeline,
        "engine_fps": round(summary["averageFps"], 3),
        "engine_seconds": round(summary["time"], 3), "engine_frames": summary["frameNumber"],
        "engine_gap_p95_ms": engine["gap_ms_p50_p95_p99_max"][1],
        "engine_gap_p99_ms": engine["gap_ms_p50_p95_p99_max"][2],
        "engine_1pct_low": engine["one_percent_low_fps"],
    }
    t_end_event = events.get("summary_json_complete")
    if stream:
        t0, t1 = stream["window"]
        fields["stream_seconds"] = round(t1 - t0, 3)
        for label, metric in [("captured_source", stream["source_captured_updates"]),
                              ("packet", stream["packet_ready"]),
                              ("decoded_changed_mae1", stream["decoded_changed_by_patch_mae"]["1.0"])]:
            fields[label+"_fps"] = metric.get("fps_between_first_and_last")
            fields[label+"_gap_p95_ms"] = (metric.get("gap_ms_p50_p95_p99_max") or [None] * 4)[1]
            fields[label+"_1pct_low"] = metric.get("one_percent_low_fps")
        quality = stream["interpolation_sample"]
        fields["moving_tiles"] = quality["tracked_moving_tiles"] if quality else None
        fields["motion_midpoint_fraction"] = quality["fraction_of_tiles_between_0.2_and_0.8"] if quality else None
        fields["capture_to_original_packet_p50_ms"] = stream["stage_delays"]["original"]["captured_input_to_ready_packet_ms_p50_p95"][0]
    elif t_end_event:
        t1 = t_end_event["monotonic"] - 6
        t0 = t1 - 50
    if t_end_event and telemetry:
        offset = t_end_event["unix"] - t_end_event["monotonic"]
        fields.update(telemetry_by_window(telemetry, offset + t0, offset + t1))
    return fields


def save_manifest(runs, output):
    recordings = []
    for data in sorted(runs.glob("*/frames.rows")):
        stream = data.with_name("stream.json")
        if not stream.exists():
            raise ValueError(f"missing verified recording for {data.parent.name}")
        result = json.loads(stream.read_text())
        recordings.append({
            "run": data.parent.name, "host_path": f"recordings/{data.parent.name}/stream.hevc", "bytes": result["clip_bytes"],
            "sha256": result["clip_sha256"], "decoded_frames": result["full_clip_verified_frames"],
            "output_pixels": [result["stream"]["width"], result["stream"]["height"]],
        })
    if not recordings:
        raise ValueError("no verified recordings")
    manifest = {"recordings": recordings, "count": len(recordings),
                "bytes_total": sum(r["bytes"] for r in recordings)}
    output.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path)
    parser.add_argument("--gpu-csv", type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    if args.manifest:
        save_manifest(args.runs, args.manifest)
    reports = [get_report(p.parent, args.gpu_csv) for p in sorted(args.runs.glob("*/engine.json"))
               if not p.parent.name.startswith("warmup")]
    if not reports:
        sys.exit("no measured runs")
    columns = list(dict.fromkeys(k for row in reports for k in row))
    writer = csv.DictWriter(sys.stdout, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(reports)
