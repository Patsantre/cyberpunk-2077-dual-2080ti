"""Verify previous benchmark exports and independently recompute every route score."""
import csv
import hashlib
import io
import json
import math
import statistics
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_game(archive, row):
    prefix = row['series'] + '/' + row['case'] + '/'
    frames_raw = archive.read(prefix + 'frames.csv')
    require(digest(frames_raw) == row['frames_sha256'], prefix + 'frame checksum')
    summary = archive.read(prefix + 'summary.json')
    require(digest(summary) == row['summary_sha256'], prefix + 'summary checksum')
    data = json.loads(summary)['Data']
    samples = csv.DictReader(io.StringIO(frames_raw.decode()), skipinitialspace=True)
    times = []
    for i, sample in enumerate(samples):
        require(int(sample['Frame index']) == i, prefix + 'frame index')
        value = float(sample['Frame time (ms)'])
        require(math.isfinite(value) and value > 0, prefix + 'frame time')
        times.append(value)
    require(len(times) == int(row['frames']) == data['frameNumber'], prefix + 'frame count')
    require(data['time'] == float(row['seconds']), prefix + 'duration')
    fps = len(times) / data['time']
    require(abs(fps - float(row['fps'])) < 1e-7 and abs(fps - data['averageFps']) < .02,
            prefix + 'average FPS')
    p95 = statistics.quantiles(times, n=100, method='inclusive')[94]
    require(abs(p95 - float(row['p95_ms'])) < 1e-7, prefix + 'p95')
    gpu = archive.read(prefix + 'gpu.csv')
    require(digest(gpu) == row['gpu_sha256'], prefix + 'telemetry checksum')
    require(len(gpu.splitlines())-1 == int(row['gpu_samples']), prefix + 'telemetry rows')


def main():
    with (ROOT/'runs.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    expected = {'dlss-placements':349, 'optimization-checks':70, 'hardware-rt':33}
    require(Counter(row['phase'] for row in rows) == expected, 'phase counts differ')
    require(len({row['frames_sha256'] for row in rows}) == len(rows), 'duplicate frame exports')
    for phase in expected:
        with zipfile.ZipFile(ROOT/(phase+'.zip')) as archive:
            selected = [row for row in rows if row['phase'] == phase]
            ids = {row['series'] + '/' + row['case'] + '/frames.csv' for row in selected}
            require({n for n in archive.namelist() if n.endswith('/frames.csv')} == ids,
                    'manifest differs from archive ' + phase)
            for row in selected:
                verify_game(archive, row)
    attempts = json.loads((ROOT/'started-without-frames.json').read_bytes())
    require(len(attempts) == 8, 'incomplete launch count differs')
    with zipfile.ZipFile(ROOT/'started-without-frames.zip') as archive:
        for a in attempts:
            prefix = '/'.join([a['phase'], a['series'], a['case']]) + '/'
            require('started' in a['files_sha256'] and 'ended' in a['files_sha256'], prefix)
            for name, sha in a['files_sha256'].items():
                require(digest(archive.read(prefix+name)) == sha, prefix + name)
    for name, sha in json.loads((ROOT/'SHA256.json').read_bytes()).items():
        require(digest((ROOT/name).read_bytes()) == sha, name)
    print(f"{len(rows)} frame exports; {sum(int(r['frames']) for r in rows)} frames; "
          f"{len(attempts)} additional launches without a frame export; checksums verified.")


if __name__ == '__main__':
    main()
