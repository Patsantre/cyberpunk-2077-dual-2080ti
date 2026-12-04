"""Verify the early game exports, their public frame tables and the diagnostic archive."""
import argparse
from collections import defaultdict
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import statistics
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
RAW_PAIRS = "ec9f073187cc40c2df853dcfbab0c972828367d7f987f2c4b0031b453c3b94ed"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def frames(rows, index_key, time_key):
    samples = []
    for index, record in enumerate(rows):
        require(int(record[index_key]) == index, f"frame index mismatch at {index}")
        value = float(record[time_key])
        require(math.isfinite(value) and value > 0, f"invalid frame duration at {index}")
        samples.append(value)
    return samples


def read_json(filename):
    return json.loads((ROOT / filename).read_bytes())


def public_tables(ssr):
    result = {}
    for relative, index, ms in (("pipeline/frames.csv", "frame", "ms"),
                                ("data/frame-times.csv", "frame_index", "frame_time_ms")):
        groups = defaultdict(list)
        with (ssr / relative).open(newline="") as f:
            for r in csv.DictReader(f):
                groups[r["run"]].append(r)
        for key, rows in groups.items():
            result[("../" + relative, key)] = frames(rows, index, ms)
    return result


def main(ssr):
    original_pairs = []
    already_public = public_tables(ssr)
    attempts = read_json("attempts.json")
    native = read_json("native-prefix.json")
    runs = read_json("runs.json")
    manifest = read_json("observations.json")
    require(len({r["id"] for r in runs}) == len(runs) == 47, "run inventory")
    require(len(attempts) == 52 and len(native) == 137, "attempt or native inventory")
    require(sum("frames_sha256" in r for r in native) == 133, "CDPR completion count")
    require({r["frames_sha256"] for r in native if "early_run" in r} ==
            {r["original_frames_sha256"] for r in runs}, "unaccounted native early export")
    require(sum("later_matrix_cases" in r for r in native) == 86, "later matrix pointers")
    total = 0
    with ZipFile(ROOT / "observations.zip") as archive:
        require(set(archive.namelist()) == set(manifest) and len(archive.namelist()) == len(manifest),
                "zip inventory mismatch")
        names = {}
        for name, item in manifest.items():
            b = archive.read(name)
            require(len(b) == item["bytes"] and sha(b) == item["sha256"], name)
            if Path(name).match("normals-worker-*.tsv"):
                rows = [line.split(b"\t") for line in b.splitlines()]
                require(rows and rows[0][:3] == [b"devices", b"GPU-A", b"GPU-B"], name + " device labels")
                for row in rows:
                    if row[0] == b"worker_complete":
                        require(row[2:3] == [b"uuid=GPU-B"], name + " worker device")
            for alias in [name, *item.get("also_recorded_as", [])]:
                require(alias not in names, "duplicate measurement alias")
                names[alias] = name
        for r in runs:
            desc = r["frames"]
            if "run" in desc:
                paths = r["original_files_in_observations_zip"]
                csv_data = archive.read(names[paths["frames.csv"]])
                summary = archive.read(names[paths["summary.json"]])
            else:
                csv_data = (ROOT / desc["file"]).read_bytes()
                summary = (ROOT / r["summary"]).read_bytes()
            real_summary, real_frames = sha(summary), sha(csv_data)
            require((real_summary, real_frames) == (r["original_summary_sha256"], r["original_frames_sha256"]), r["id"])
            original_pairs.append(real_summary + " " + real_frames + "\n")
            rows = csv.DictReader(io.StringIO(csv_data.decode()), skipinitialspace=True)
            ms = frames(rows, "Frame index", "Frame time (ms)")
            if "run" in desc:
                require(already_public[desc["file"], desc["run"]] == ms, f"public table mismatch: {r['id']}")
            d = json.loads(summary)["Data"]
            require(len(ms) == r["frame_count"] == d["frameNumber"], r["id"] + " frame count")
            measured_fps = len(ms) / d["time"]
            require(abs(r["fps"]-measured_fps) < 1e-6 and abs(d["averageFps"]-measured_fps) < 0.01 and
                    r["seconds"] == d["time"], r["id"] + " FPS/duration")
            require(math.isclose(statistics.quantiles(ms,n=100,method="inclusive")[94],r["p95_ms"],abs_tol=1e-6),
                    r["id"] + " p95")
            total += len(ms)
    require(sha("".join(sorted(original_pairs)).encode()) == RAW_PAIRS, "original paired SHA-256 register mismatch")
    print(f"Verified {len(runs)} early exports and {total:,} frames, including {len(already_public)} previously "
          f"published frame series; {len(manifest)} distinct supporting files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ssr-root", type=Path, default=ROOT.parent)
    main(parser.parse_args().ssr_root)
