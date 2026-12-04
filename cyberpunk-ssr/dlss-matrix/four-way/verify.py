"""Check the 45 game exports and their recorded two-board power limits. Python 3.8+."""
import argparse
import csv
from datetime import datetime, timedelta
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import sys
from collections import Counter
from zipfile import ZipFile


# Transcribed from the case lists of the 29 archived benchmark blocks.
BLOCKS = {
    "rtblendfirst": [1761, 1762, 1763, 1764],
    "rtblendproof": [1760],
    "rtblendsecond": [1765, 1766, 1767, 1768],
    "rtcxcolor": [1638], "rtcxdual": [1634], "rtcxfull": [1635],
    "rtcxinputs": [1631], "rtcxrepeat": [1636],
    "rtixadmit": [1610], "rtixcurrent": [1620], "rtixcurrentlive": [1621],
    "rtixcurrentone": [1622], "rtixcurrentpixels": [1625],
    "rtixfullone": [1627], "rtixfullpixels": [1629], "rtixfullthree": [1626],
    "rtixgate": [1614], "rtrefcontrol": [1680], "rtshcache": [1677],
    "rtshcacheb": [1678, 1679], "rtshdistanceb": [1704, 1705], "rtshdistref": [1706],
    "rtshfind": [1650, 1651], "rtshgvis": [1700], "rtshgvisb": [1701, 1702],
    "rtssrcontrol": [1600, 1601], "rtssrrton": [1606, 1607],
    "rtssrweighted": [1602, 1603, 1604, 1605], "rtssrwet": [1681, 1682],
}
MEASUREMENTS = {"frames.csv", "gpu.csv", "summary.json"}
REQUIRED = MEASUREMENTS | {"input-settings.json", "output-settings.json", "cdpr-frames-mtime.txt"}
# SHA-256 of sorted "runID/filename sha256\n" records for the original 135 measurement files.
ORIGINAL_MEASUREMENTS = "0a65aeff6dbe962940073eff424762fe055fc06f4bd8acf8f7e01679279f93ba"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        check(key not in result, f"duplicate JSON key {key}")
        result[key] = value
    return result


def read_json(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_fields)


def check_close(actual, expected, label):
    # The game stores its average as float32. runs.json retains at least three decimals.
    check(math.isclose(actual, expected, rel_tol=0, abs_tol=0.00051),
          f"{label}: published {actual}, recalculated {expected}")


def telemetry(run, elapsed):
    stamp = (run / "cdpr-frames-mtime.txt").read_text().strip()
    # datetime represents microseconds. Linux stat also exports up to 3 extra digits.
    stamp = re.sub(r"(\.\d{6})\d{1,3}(?= [+-]\d{4}$)", r"\1", stamp)
    end = datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S.%f %z")
    start = end - timedelta(seconds=elapsed)
    readings = {0: [], 1: []}
    with (run / "gpu.csv").open(newline="") as f:
        for row in csv.DictReader(f, skipinitialspace=True):
            clock = datetime.strptime(row["timestamp"], "%Y/%m/%d %H:%M:%S.%f")
            instant = clock.replace(tzinfo=end.tzinfo)
            board = int(row["index"])
            check(board in readings, f"{run.name}: unexpected GPU index {board}")
            if start <= instant <= end:
                check(float(row["power.limit [W]"]) == 250.0, f"{run.name}: GPU{board} power limit")
                readings[board].append(instant)
    for board, times in readings.items():
        check(times, f"{run.name}: GPU{board} has no scored readings")
        # nvidia-smi was sampled once per second. Check coverage at both ends and inside.
        edges = [start, *times, end]
        seconds = [(b-a).total_seconds() for a, b in zip(edges, edges[1:])]
        check(min(seconds) >= 0 and max(seconds) <= 2.0 and len(set(times)) == len(times),
              f"{run.name}: gap or out-of-order samples on GPU{board}")
    return sum(len(samples) for samples in readings.values())


def verify_run(record, run, originals):
    files = record["files"]
    check(REQUIRED <= set(files), f"{run.name}: missing manifest entries {REQUIRED - set(files)}")
    for name, expected_hash in files.items():
        relative = Path(name)
        check(not relative.is_absolute() and ".." not in relative.parts, f"{run.name}: invalid file path")
        digest = hashlib.sha256((run / relative).read_bytes()).hexdigest()
        check(digest == expected_hash, f"{run.name}/{name}: SHA-256 mismatch")
        if name in MEASUREMENTS:
            originals.append(f"{run.name}/{name} {digest}\n")

    game = read_json(run / "summary.json")["Data"]
    durations = []
    with (run / "frames.csv").open(newline="") as f:
        for index, row in enumerate(csv.DictReader(f, skipinitialspace=True)):
            check(int(row["Frame index"]) == index, f"{run.name}: missing or duplicate frame {index}")
            ms = float(row["Frame time (ms)"])
            check(math.isfinite(ms) and ms > 0, f"{run.name}: invalid frame duration {ms}")
            durations.append(ms)
    count, elapsed = len(durations), game["time"]
    check(count == game["frameNumber"] == record["frames"] and count > 1, f"{run.name}: frame count")
    check(math.isfinite(elapsed) and elapsed > 0, f"{run.name}: invalid route duration")
    fps = count / elapsed
    p95 = statistics.quantiles(durations, n=100, method="inclusive")[94]
    check_close(record["seconds"], elapsed, f"{run.name} seconds")
    check_close(game["averageFps"], fps, f"{run.name} CDPR FPS")
    check_close(record["fps"], fps, f"{run.name} FPS")
    check_close(record["p95_ms"], p95, f"{run.name} p95")
    return count, telemetry(run, elapsed)


def verify(dataset):
    expected = {f"r{n}": block for block, ids in BLOCKS.items() for n in ids}
    manifest = read_json(dataset / "runs.json")
    rows = manifest["runs"]
    indexed = {r["id"]: r["block"] for r in rows}
    check(len(indexed) == len(rows), "duplicate run ID in runs.json")
    check(indexed == expected, "run IDs or block assignments differ from the original 29 blocks")
    bundles = manifest["observer_archives"]
    folder = dataset / "observers"
    check(set(bundles) == set(BLOCKS) == {p.stem for p in folder.glob("*.zip")}, "missing observer block")
    counts = Counter()
    for block, info in bundles.items():
        path = folder / (block + ".zip")
        check(hashlib.sha256(path.read_bytes()).hexdigest() == info["sha256"], f"{block}: observer archive hash")
        with ZipFile(path) as archive:
            names = archive.namelist()
            check(len(set(names)) == len(names) == info["members"] and archive.testzip() is None,
                  f"{block}: observer archive contents")
            for name in names:
                key = name.split("/", 1)[0]
                check(indexed.get(key) == block, f"{block}: unexpected observer run {key}")
                counts[key] += 1
    check(sum(counts.values()) == 650 and all(counts[r["id"]] == r["observer_files"] for r in rows),
          "observer journal count differs from the source")
    actual = {p.name for p in (dataset / "runs").iterdir() if p.is_dir()}
    check(actual == set(expected), "run directories differ from the original run register")
    frames, readings, originals = 0, 0, []
    for row in rows:
        count, samples = verify_run(row, dataset / "runs" / row["id"], originals)
        frames += count
        readings += samples
    digest = hashlib.sha256("".join(sorted(originals)).encode("ascii")).hexdigest()
    check(digest == ORIGINAL_MEASUREMENTS, "game exports or GPU telemetry differ from the original archive")
    print(f"Verified {len(rows)} runs in {len(BLOCKS)} blocks, {frames:,} frames, "
          f"{readings:,} scored GPU readings at 250 W on two boards.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, nargs="?", default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    try:
        verify(args.dataset)
    except (KeyError, ValueError, TypeError, OSError) as exc:
        sys.exit(f"Verification failed: {exc}")
