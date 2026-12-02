#!/usr/bin/env python3
"""Measure timed Cyberpunk captures after the run, without a GPU or game process."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view


WIDTH, HEIGHT = 320, 180
THRESHOLDS = (0.25, 1.0, 2.0)


def percentiles(values, quantiles):
    if not len(values):
        return None
    return [round(float(v), 4) for v in np.percentile(values, quantiles)]


def cadence(times, start, end):
    times = np.asarray(times)
    intervals = np.diff(times) * 1000
    if not len(intervals):
        return {"events": len(times), "intervals": 0}
    slow_count = math.ceil(len(intervals) * 0.01)
    bins = start + np.arange(math.floor(end - start) + 1)
    # Half-open bins, including the last complete bin.
    per_second = np.diff(np.searchsorted(times, bins))
    return {
        "events": len(times), "intervals": len(intervals),
        "fps_between_first_and_last": round(1000 / float(intervals.mean()), 3),
        "events_per_requested_second": round(len(times) / (end - start), 3),
        "gap_ms_p50_p95_p99_max": percentiles(intervals, [50, 95, 99, 100]),
        "one_percent_low_fps": (round(1000 / float(np.sort(intervals)[-slow_count:].mean()), 3)
                                if len(intervals) >= 100 else None),
        "gaps_over_25ms": int((intervals > 25).sum()),
        "minimum_events_in_full_second": int(per_second.min()) if len(per_second) else None,
    }


def read_rows(timing, layout):
    rows = np.loadtxt(timing, ndmin=2)
    if len(rows) < 3 or rows.shape[1] != 8 or not np.isfinite(rows).all():
        raise ValueError("expected at least 3 finite eight-column timing rows")
    if not np.array_equal(rows[:, 0], np.arange(len(rows))):
        raise ValueError("non-contiguous frame indexes")
    if (np.diff(rows[:, 1:5], axis=1) < 0).any() or (np.diff(rows[:, 4]) <= 0).any():
        raise ValueError("invalid capture/availability/submit/packet clock ordering")
    if layout == "x2":
        if (len(rows) % 2 or not np.array_equal(rows[:, 5], rows[:, 0] // 2)
                or not np.array_equal(rows[:, 6], rows[:, 0] % 2)
                or not np.array_equal(rows[::2, 1], rows[1::2, 1])):
            raise ValueError("x2 pairs and timestamps do not match stream.cpp")
    capture = rows[1::2, 1] if layout == "x2" else rows[:, 1]
    if (np.diff(capture) <= 0).any():
        raise ValueError("original capture times are not strictly increasing")

    if layout == "native" and not np.isin(rows[:, 6], [0, 1]).all():
        raise ValueError("unexpected NvFBC new-frame flag")
    sizes = rows[:, 7]
    if (sizes <= 0).any() or not np.array_equal(sizes, sizes.astype("int64")):
        raise ValueError("invalid packet size")
    return rows


def verify_bitstream(rows, hevc, ffprobe):
    info = subprocess.run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=width,height,codec_name,has_b_frames:packet=size", "-of", "json",
                           str(hevc)], check=True, stdout=subprocess.PIPE)
    info = json.loads(info.stdout)
    stream, = info["streams"]
    if stream["codec_name"] != "hevc" or stream["has_b_frames"] != 0:
        raise ValueError("the index mapping requires HEVC without B-frame reordering")
    recorded_sizes = rows[:, 7].astype("int64")
    packet_sizes = np.array([int(p["size"]) for p in info["packets"]], dtype="int64")
    if len(rows) != len(packet_sizes):
        raise ValueError("frame or packet-size mismatch between timing and HEVC")
    ends = recorded_sizes.cumsum()
    deltas = packet_sizes.cumsum() - ends
    if ends[-1] != hevc.stat().st_size or deltas[-1] != 0 or abs(deltas).max() > 1:
        raise ValueError("bitstream packet boundaries do not match encoder rows")
    # Annex B parsers can assign a single zero byte to the adjacent start code.
    with hevc.open("rb") as f:
        for i in np.flatnonzero(deltas):
            f.seek(int(ends[i] + min(0, deltas[i])))
            if f.read(1) != b"\0":
                raise ValueError("non-zero byte shifted between adjacent access units")
        f.seek(0)
        digest = hashlib.sha256()
        for part in iter(lambda: f.read(4 * 1024 * 1024), b""):
            digest.update(part)
    return stream, digest.hexdigest()


def patch_shift(template, target, x, y):
    radius = 7
    height, width = template.shape
    ref = template.astype("float32")
    ref -= ref.mean()
    ref_energy = (ref * ref).sum()
    if ref_energy < width * height * 25:
        return None
    search = target[y-radius:y+height+radius, x-radius:x+width+radius].astype("float32")
    windows = sliding_window_view(search, template.shape)
    centered = windows - windows.mean(axis=(-1, -2), keepdims=True)
    energies = np.einsum("yxij,yxij->yx", centered, centered)
    corr = np.einsum("ij,yxij->yx", ref, centered) / np.sqrt(np.maximum(energies * ref_energy, 1))
    iy, ix = np.unravel_index(corr.argmax(), corr.shape)
    peak = corr[iy, ix]
    if peak < 0.90 or ix in (0, 2 * radius) or iy in (0, 2 * radius):
        return None
    corr[max(0, iy-1):iy+2, max(0, ix-1):ix+2] = -1
    if peak - corr.max() < 0.015:
        return None
    return np.array([ix - radius, iy - radius])


def midpoint_tracks(before, middle, after):
    fractions = []
    for y in (35, 75, 115, 145):
        for x in (40, 110, 190, 255):
            patch = before[y:y+12, x:x+16]
            full = patch_shift(patch, after, x, y)
            if full is None or full.dot(full) < 4:
                continue
            mid = patch_shift(patch, middle, x, y)
            if mid is None:
                continue
            ratio = mid.dot(full) / full.dot(full)
            if np.linalg.norm(mid - ratio * full) <= 1.5:
                fractions.append(float(ratio))
    return fractions


def visual(gray):
    # Four fixed luma patches away from the game HUD. These are decoded pixels.
    return np.stack([gray[y:y+16, x:x+64] for x, y in
                     ((48, 44), (204, 46), (58, 113), (202, 111))]).astype("int16")


def max_patch_delta(a, b):
    return np.abs(a - b).mean(axis=(1, 2)).max()


def decode(rows, clip, start, end, layout, ffmpeg, overview):
    ready = rows[:, 4]
    changes = {q: [] for q in THRESHOLDS}
    quality = []
    fractions = []
    different_from_both = eligible_triples = 0
    near_previous_only = near_next_only = near_both = 0
    older = previous = older_patches = previous_patches = None
    next_probe = start
    next_thumb = ready[0]
    thumbnails, thumb_index = [], []
    cmd = [ffmpeg, "-v", "error", "-nostdin", "-xerror", "-threads", "4", "-i", str(clip),
           "-map", "0:v:0", "-filter_threads", "2", "-vf", f"scale={WIDTH}:{HEIGHT}:flags=area",
           "-fps_mode", "passthrough", "-pix_fmt", "gray", "-f", "rawvideo", "-"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as p:
        try:
            for i, t in enumerate(ready):
                image = p.stdout.read(WIDTH * HEIGHT)
                if len(image) != WIDTH * HEIGHT:
                    raise ValueError(f"short HEVC decode before frame {i}")
                current = np.frombuffer(image, np.uint8).reshape(HEIGHT, WIDTH)
                if overview and t >= next_thumb:
                    next_thumb += 2.0
                    thumbnails.append(current[::2, ::2].copy())
                    thumb_index.append({"index": i, "packet_ready": float(t), "inside_window": bool(start <= t < end)})
                patches = visual(current)
                if previous is not None and start <= t < end:
                    delta = max_patch_delta(patches, previous_patches)
                    for q in THRESHOLDS:
                        if delta > q:
                            changes[q].append(float(t))
                if layout == "x2" and i >= 3 and i % 2 and start <= ready[i-2] and t < end:
                    # original(i-2), generated(i-1), original(i); the startup pair is excluded.
                    if max_patch_delta(older_patches, patches) > 1:
                        eligible_triples += 1
                        from_previous = max_patch_delta(older_patches, previous_patches)
                        from_next = max_patch_delta(previous_patches, patches)
                        if min(from_previous, from_next) > 1:
                            different_from_both += 1
                        elif from_previous <= 1 and from_next > 1:
                            near_previous_only += 1
                        elif from_next <= 1 and from_previous > 1:
                            near_next_only += 1
                        else:
                            near_both += 1
                    if t >= next_probe:
                        next_probe = t + 0.5
                        tracks = midpoint_tracks(older, previous, current)
                        fractions.extend(tracks)
                        quality.append({"generated_index": i-1, "tiles": len(tracks),
                                        "tiles_with_fraction_0.2_to_0.8": sum(0.2 <= v <= 0.8 for v in tracks)})
                older, previous = previous, current
                older_patches, previous_patches = previous_patches, patches
            if p.stdout.read(1):
                raise ValueError("decoded frames exceed packet count")
        except BaseException:
            p.kill()
            raise
        if p.wait():
            raise ValueError("HEVC decoding failed")
    distinct = {str(q): cadence(v, start, end) for q, v in changes.items()}
    if thumbnails:
        # A two-second grid over the entire capture allows independent inspection of boundaries.
        sheet = np.zeros((math.ceil(len(thumbnails) / 6) * 90, 6 * 160), dtype=np.uint8)
        for i, tile in enumerate(thumbnails):
            y, x = i // 6 * 90, i % 6 * 160
            sheet[y:y+90, x:x+160] = tile
        subprocess.run([ffmpeg, "-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "gray",
                        "-s", f"{sheet.shape[1]}x{sheet.shape[0]}", "-i", "-", "-frames:v", "1",
                        "-q:v", "4", str(overview)], input=sheet.tobytes(), check=True)
    if layout != "x2":
        return distinct, None, thumb_index
    denom = len(fractions)
    return distinct, {
        "changing_original_pairs_above_1_level": eligible_triples,
        "middle_differs_from_both_above_1_level": different_from_both,
        "middle_near_previous_only_at_1_level": near_previous_only,
        "middle_near_next_only_at_1_level": near_next_only,
        "middle_near_both_at_1_level": near_both,
        "sampled_triplets": len(quality),
        "triplets_with_at_least_3_tracked_tiles": sum(row["tiles"] >= 3 for row in quality),
        "tracked_moving_tiles": denom,
        "motion_fraction_p10_p50_p90": percentiles(fractions, [10, 50, 90]),
        "fraction_of_tiles_between_0.2_and_0.8":
            round(sum(0.2 <= f <= 0.8 for f in fractions) / denom, 4) if denom else None,
        "tiles_per_triplet": quality,
    }, thumb_index


def scene_window(events_path):
    events = json.loads(events_path.read_text())
    completed = [e["monotonic"] for e in events if e["event"] == "summary_json_complete"]
    if len(completed) != 1:
        raise ValueError("expected one summary_json_complete event")
    end = float(completed[0]) - 6
    return end - 50, end


def measure_timing(rows, t0, t1, layout):
    if not rows[0, 4] <= t0 < t1 <= rows[-1, 4]:
        raise ValueError(f"interval must be covered by packet-ready times {rows[0,4]}..{rows[-1,4]}")
    times = rows[:, 4]
    sel = (times >= t0) & (times < t1)
    source = rows[1::2] if layout == "x2" else rows
    source_times = source[:, 1] if layout == "x2" else rows[rows[:, 6] == 1, 2]
    capture_col = 1 if layout == "x2" else 2
    by_phase = {}
    for phase, group in ([("generated", rows[::2]), ("original", source)] if layout == "x2"
                         else [("original", rows)]):
        g = group[(group[:, 4] >= t0) & (group[:, 4] < t1)]
        by_phase[phase] = {
            "captured_input_to_ready_packet_ms_p50_p95":
                percentiles(1000 * (g[:, 4] - g[:, capture_col]), [50, 95]),
            "encoder_entry_to_ready_ms_p50_p95":
                percentiles(1000 * (g[:, 4] - g[:, 3]), [50, 95]),
        }
    return {
        "source_capture_event_type": "changed_signature" if layout == "x2" else "NvFBC_bIsNewFrame",
        "source_captured_updates": cadence(source_times[(source_times >= t0) & (source_times < t1)], t0, t1),
        "packet_ready": cadence(times[sel], t0, t1), "stage_delays": by_phase,
        "encoded_video_megabits_per_window_second": round(float(rows[sel, 7].sum()) * 8e-6 / (t1 - t0), 3),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("timing", type=Path)
    ap.add_argument("hevc", type=Path)
    ap.add_argument("--events", type=Path, help="benchmark events.json on the capture clock (reproduces the published window)")
    ap.add_argument("--start", type=float, help="explicit window start on the host monotonic clock")
    ap.add_argument("--end", type=float, help="exclusive end on the same clock")
    ap.add_argument("--layout", choices=["x2", "native"], required=True)
    ap.add_argument("--overview", type=Path, help="write a JPEG contact sheet of the entire capture")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--ffprobe", default="ffprobe")
    args = ap.parse_args()
    if args.events is not None:
        if args.start is not None or args.end is not None:
            ap.error("use either --events or both --start and --end")
        t0, t1 = scene_window(args.events)
    else:
        if args.start is None or args.end is None:
            ap.error("pass --events or both --start and --end")
        t0, t1 = args.start, args.end
    rows = read_rows(args.timing, args.layout)
    stream, sha256 = verify_bitstream(rows, args.hevc, args.ffprobe)
    timing_metrics = measure_timing(rows, t0, t1, args.layout)
    distinct, quality, proof = decode(rows, args.hevc, t0, t1, args.layout, args.ffmpeg, args.overview)
    result = {
        "timing": str(args.timing), "clip": str(args.hevc), "layout": args.layout,
        "clip_bytes": args.hevc.stat().st_size, "clip_sha256": sha256,
        "full_clip_verified_frames": len(rows), "stream": stream, "window": [t0, t1],
        **timing_metrics,
        "decoded_changed_by_patch_mae": distinct, "interpolation_sample": quality,
        "overview_frames_row_major": proof,
    }
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
