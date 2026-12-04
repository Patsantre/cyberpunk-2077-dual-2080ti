"""Verify the original Cyberpunk benchmark exports for December 3–4, 2026 (Moscow time)."""
from collections import Counter
import csv
from datetime import datetime, timedelta
import hashlib
import io
import json
import math
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
DAYS = {"2026-12-03": (246, 405531), "2026-12-04": (292, 448081)}
# Hash of the sorted CDPR directory name and the two hashes obtained on the game host.
SOURCE_FINGERPRINT = "842d6d80e68cf972d0ac0db2bb02338a8f5a94fc791f60f0fbcd48a9fb813b0b"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_hash(content):
    return hashlib.sha256(content).hexdigest()


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def experiment_sources():
    base = ROOT.parent
    sources = {}
    for r in json.loads((base / "early-series/runs.json").read_bytes()):
        sources["early-series", r["id"]] = (r["original_summary_sha256"], r["original_frames_sha256"])
    for r in read_csv(base / "dlss-matrix/previous/runs.csv"):
        sources["dlss-matrix/previous", r["series"]+"/"+r["case"]] = (r["summary_sha256"], r["frames_sha256"])
    for r in json.loads((base / "dlss-matrix/four-way/runs.json").read_bytes())["runs"]:
        sources["dlss-matrix/four-way", r["id"]] = (r["files"]["summary.json"], r["files"]["frames.csv"])
    return sources


def main():
    records = read_csv(ROOT / "completed.csv")
    launches = read_csv(ROOT / "launches/launches.csv")
    failures = read_csv(ROOT / "launches/attempts-without-fps.csv")
    successful = [row for row in launches if row["cdpr_report"]]
    unscored = [row for row in launches if not row["cdpr_report"]]
    require(len(launches) == 548 and len(unscored) == len(failures) == 10, "launch count")
    require(len(successful) == len(records), "complete launch count")
    launched = {row["cdpr_report"]: (row["summary_sha256"], row["frames_sha256"]) for row in successful}
    exported = {row["cdpr_id"]: (row["summary_sha256"], row["frames_sha256"]) for row in records}
    require(launched == exported, "game launches and source exports differ")
    def attempt(row):
        return row["series"], row["case"], row["started_msk"]
    require({attempt(row) for row in unscored} == {attempt(row) for row in failures}, "unscored launch list")
    counts = Counter(r["day_msk"] for r in records)
    require(counts == {day: count for day, (count, _) in DAYS.items()}, "unexpected day counts")
    ids = [r["cdpr_id"] for r in records]
    require(len(set(ids)) == len(ids) and len({r["frames_sha256"] for r in records}) == len(ids), "duplicate run")
    sources = experiment_sources()
    fingerprint = []
    for day, (_, expected_frames) in DAYS.items():
        frames = 0
        wanted = set()
        with ZipFile(ROOT / (day+".zip")) as archive:
            for row in (r for r in records if r["day_msk"] == day):
                run = row["cdpr_id"]
                finish = datetime.fromisoformat(row["frames_exported_at_msk"])
                require(finish.utcoffset() == timedelta(hours=3) and finish.date().isoformat() == day, run)
                names = (run+"/summary.json", run+"/frames.csv")
                wanted.update(names)
                summary, data = (archive.read(name) for name in names)
                pair = (file_hash(summary), file_hash(data))
                require(pair == (row["summary_sha256"], row["frames_sha256"]), f"{run}: file hash")
                require(pair == sources[row["dataset"], row["experiment"]], f"{run}: experiment/source mismatch")
                fingerprint.append(f"{run} {pair[0]} {pair[1]}\n")
                game = json.loads(summary)["Data"]
                samples = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig")), skipinitialspace=True))
                n = len(samples)
                require(n == int(row["frames"]) == game["frameNumber"] and n > 0, f"{run}: frame count")
                for i, frame in enumerate(samples):
                    ms = float(frame["Frame time (ms)"])
                    require(int(frame["Frame index"]) == i and math.isfinite(ms) and ms > 0, f"{run}: frame {i}")
                require(float(row["seconds"]) == game["time"] and game["time"] > 0, f"{run}: duration")
                require(math.isclose(n/game["time"], game["averageFps"], abs_tol=.01)
                        and float(row["fps"]) == game["averageFps"], f"{run}: FPS")
                frames += n
            require(len(archive.namelist()) == len(wanted) and set(archive.namelist()) == wanted, f"{day}: members")
        require(frames == expected_frames, f"{day}: total frames")
        print(f"{day}: {counts[day]} original CDPR exports, {frames:,} frames")
    require(file_hash("".join(sorted(fingerprint)).encode()) == SOURCE_FINGERPRINT, "source inventory mismatch")
    print(f"{len(launches)} confirmed launches; {len(records)} matched reports; {len(failures)} attempts without FPS")


if __name__ == "__main__":
    main()
