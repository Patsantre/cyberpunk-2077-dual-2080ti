import csv
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def read_csv(name):
    with (ROOT / name).open(newline='') as source:
        return list(csv.DictReader(source))


def case_key(row):
    return row['series'], row['case']


def time_msk(value):
    # Python 3.8 accepts microseconds. Preserve original nanoseconds in the CSV.
    iso_microseconds = re.sub(r'(\.\d{6})\d+(?=[+-])', r'\1', value)
    instant = datetime.fromisoformat(iso_microseconds)
    assert instant.utcoffset().total_seconds() == 10800, value
    return instant


launches = read_csv('launches.csv')
complete = [row for row in launches if row['cdpr_report']]
unscored = {case_key(row) for row in launches if not row['cdpr_report']}
assert len(launches) == len({case_key(row) for row in launches}) == 548
assert len(complete) == len({row['cdpr_report'] for row in complete}) == 538
for column in ('summary_sha256', 'frames_sha256'):
    digests = {row[column] for row in complete}
    assert len(digests) == 538 and all(re.fullmatch('[0-9a-f]{64}', v) for v in digests)

for row in launches:
    start = time_msk(row['started_msk'])
    assert row['proton_command'] == 'Cyberpunk2077.exe'
    if row['ended_msk']:
        assert time_msk(row['ended_msk']) >= start
    if row['cdpr_report']:
        t = time_msk(row['cdpr_frames_mtime_msk'])
        assert '2026-12-03' <= t.date().isoformat() <= '2026-12-04'
        assert start <= t
        assert int(row['frame_count']) > 0 and float(row['cdpr_average_fps']) > 0
    else:
        assert row['no_score_reason'] and not any(row[k] for k in (
            'cdpr_average_fps', 'duration_s', 'frame_count', 'frames_sha256', 'summary_sha256'
        ))
assert Counter(row['cdpr_frames_mtime_msk'][:10] for row in complete) == {
    '2026-12-03': 246, '2026-12-04': 292
}
assert Counter(row['started_msk'][:10] for row in launches) == {
    '2026-12-02': 1, '2026-12-03': 251, '2026-12-04': 296
}
assert Counter(row['cohort'] for row in complete) == {
    'early-render': 41, 'dlss-placements': 349, 'optimization-checks': 70,
    'hardware-rt': 33, 'four-way': 45
}
assert len(unscored) == 10
assert unscored == {case_key(row) for row in read_csv('attempts-without-fps.csv')}
evidence = json.loads((ROOT / 'unscored-evidence.json').read_text())
assert unscored == {case_key(row) for row in evidence}
for row in evidence:
    assert {'started', 'steam-1091500.log'} <= row['files'].keys()
    for source in row['files'].values():
        assert source['bytes'] >= 0 and re.fullmatch('[0-9a-f]{64}', source['sha256'])
journal = read_csv('user-journal.csv')
assert len(journal) == 1368
starts = {(item['time_msk'], item['unit']) for item in journal if item['event'] == 'started'}
assert len(starts) == 710
cases = {case_key(row) for row in launches}
plans = read_csv('explicit-service-cases.csv')
assert len(plans) == 458 and sum(row['matching_game_launch'] == 'no' for row in plans) == 2
for row in plans:
    assert (row['time_msk'], row['unit']) in starts
    assert (row['matching_game_launch'] == 'yes') == (case_key(row) in cases)
assert len(read_csv('non-game-candidates.csv')) == 6
print('Verified 548 game launch records, 538 complete CDPR report identifiers, '
      '10 unscored attempts and 458 explicit service arguments.')
