"""Verify published ray answers, solar GPU timestamps, and SSR pixel comparisons with Python 3."""
import csv
import gzip
import hashlib
import json
import re
import statistics
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read_json(path):
    return json.loads(path.read_bytes())


def compressed_csv(path):
    with gzip.open(path, 'rt', newline='') as file:
        yield from csv.DictReader(file)


def check_reflections():
    total = 0
    for expected_file in sorted((ROOT/'intersections/evidence').glob('*/verified-returns.json')):
        for reference in read_json(expected_file):
            digest = hashlib.sha256()
            count = misses = 0
            path = expected_file.parent/f"answers-{reference['token']}.csv.gz"
            for row in compressed_csv(path):
                answer, repeat = int(row['answer_u32']), int(row['count'])
                assert answer in (0, 1) and repeat > 0, path
                digest.update(struct.pack('<I', answer)*repeat)
                count += repeat
                misses += answer*repeat
            assert (count, misses) == (reference['entries'], reference['certified_misses']), path
            assert digest.hexdigest() == reference['SHA256'], path
            total += count
    return total


def check_solar():
    total = compared = 0
    for events in sorted((ROOT/'shadows/events').glob('r*/events.csv')):
        with events.open(newline='') as file:
            for event in csv.DictReader(file):
                path = events.parent/f"rays-{event['token']}.csv.gz"
                count = certified = differences = applied = 0
                for row in compressed_csv(path):
                    answer, repeat = int(row['gpu1_word_u32']), int(row['count'])
                    assert repeat > 0
                    count += repeat
                    certified += bool(answer)*repeat
                    if 'gpu0_native_word_u32' in row:
                        compared += repeat
                        native = int(row['gpu0_native_word_u32'])
                        used = int(row['gpu0_consumed'])
                        expected = 0x461c4000 if answer == 1 else answer if 'opaque_distances' in event else 0
                        different = bool(answer) and expected != native
                        assert used == int(bool(answer) and not different), path
                        differences += different*repeat
                        applied += used*repeat
                assert count == int(event['active']) and certified == int(event['certified']), path
                if events.parent.name == 'r1706':
                    assert differences == int(event['mismatch']) and applied == int(event['applied']), path
                total += count
    return total, compared


def check_timestamps():
    source = ROOT/'shadows/events/r1650'
    samples = list(compressed_csv(source/'gpu-timestamps.csv.gz'))
    presents = list(compressed_csv(source/'present-commands.csv.gz'))
    reference = read_json(ROOT/'shadows/r1650-timing.json')
    assert len(presents) == reference['accepted_presents']
    for stage, values in reference['sites'].items():
        times = [int(row['duration_ns'])/1e6 for row in samples if row['stage'] == stage]
        assert len(times) == values['gpu_samples'] and sum(int(row[stage]) for row in presents) == values['submitted']
        assert statistics.median(times) == values['median_ms_per_dispatch']
    return len(samples), len(presents)


def check_ssr():
    checks = 0
    for label in ('rtssrweighted', 'rtssrrton', 'rtblendproof'):
        run, = (r for r in read_json(ROOT/f'evidence/{label}.json') if r['diagnostic'])
        number = run['run'].split('-')[-1]
        path = ROOT/f'ssr/events/{number}-ssr-pair.tsv'
        raw = [dict(re.findall(r'(\w+)=([^\s]+)', line))
               for line in path.read_text().splitlines() if line.startswith('live_check\t')]
        assert len(raw) == run['proof']['checked']
        assert len({r['seq'] for r in raw}) == len(raw)
        for r in raw:
            assert r['pixels'] == '3686400' and r['color_different'] == r['mask_different'] == r['result'] == '0', path
        checks += len(raw)
    return checks


if __name__ == '__main__':
    print('Verified RT-reflection ray answers:', check_reflections())
    solar, compared = check_solar()
    print('Verified solar ray answers:', solar, 'with individual native references:', compared)
    print('Verified solar GPU timestamps and presents:', *check_timestamps())
    print('Verified SSR image comparisons:', check_ssr())
