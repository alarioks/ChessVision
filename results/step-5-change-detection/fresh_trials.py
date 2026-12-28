"""Run with Python 3 on M1 from the repository root. No detector tuning."""
import csv
from statistics import median
import json
from pathlib import Path
from collections import Counter

OUT = Path(__file__).resolve().parent
# Capture time and ID suffix. Zero-based, inclusive visual review windows.
# Last clear before, first/last blocked, first readable after, optional
# stable core (first, last, visibly covered square). Gaps are unlabelled.
TRIALS = {
    '090121-b149c171': None,
    '093415-a8e9a2e4': None,
    '094331-11230d48': None,
    '105416-d2c6553e': (40, 42, 51, 52),
    '110716-6a439b47': (28, 29, 39, 40),
    '112231-f16996b0': (38, 39, 49, 50),
    '113812-f887c4d7': (28, 30, 97, 98, 36, 88, 'e7'),
    '113900-8d66904d': (25, 27, 91, 93, 32, 88, 'd8'),
    '121757-316bad67': (32, 33, 99, 100, 42, 94, 'e5'),
    '125733-4c2162e5': (27, 28, 102, 103, 52, 82, 'e5'),
    '130602-1f2dcf9c': (29, 30, 97, 98, 60, 84, 'f5'),
    '131504-f1bf4ac3': (30, 31, 93, 94, 48, 86, 'e5'),
    '132351-e0edce13': None,
    '141603-b73c540a': None,
    '144828-c9799bc3': None,
    '145956-8a883524': None,
    '151933-1050c0a2': None,
    '200735-4be28222': None,
    '204647-19be6434': (30, 31, 101, 103, 38, 98, 'h4'),
    '213411-99846f8d': (29, 31, 96, 97, 36, 93, 'g4'),
    '221352-05f3382b': (41, 43, 97, 98, 48, 94, 'g4'),
}


def windows(test, spec, n, take):
    if spec is None:
        yield 'clear', 0, n - 1
        return
    end, first, last, after, *_ = spec
    yield 'clear', 0, end
    yield 'blocked', first, last
    if test == 'hand' and take == 1:
        yield 'return', after, 107
        yield 'blocked', 109, 114
        after = 115
    yield 'move' if test in ('move', 'pause') else 'return', after, n - 1


def save(name, rows):
    with (OUT / ('fresh_' + name + '.csv')).open('w', newline='') as f:
        writer = csv.DictWriter(f, rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def measure(rows, phase, spec):
    blocked = phase == 'blocked'
    counts = Counter(frames=len(rows), blocked=len(rows) * blocked,
                     readable=len(rows) * (not blocked))
    delays = {}
    for gate in ('edge', 'pilot'):
        values = [r[gate + '_clear'] for r in rows]
        counts[gate + '_unknown'] = values.count('')
        counts[gate + '_false'] = values.count('True') if blocked else 0
        counts[gate + '_miss'] = 0 if blocked else len(rows) - values.count('True')
        delays[gate + '_seconds'] = ''
        if phase in ('return', 'move'):
            first = next((r for r in rows if r[gate + '_clear'] == 'True'), None)
            delays[gate + '_seconds'] = ('none' if not first else
                round(float(first['seconds']) - float(rows[0]['seconds']), 3))
    for r in rows:
        ok = r['lighting_ok'] == 'True'
        flags = set(r['candidates'].split())
        core = blocked and len(spec) > 4 and spec[4] <= int(r['frame']) <= spec[5]
        counts.update(dict(
            false_with_fit=int(blocked and ok and r['edge_clear'] == 'True'),
            raw_probe=int(core and spec[6] in flags),
            still=int(r['still'] == 'True'), aligned=int(r['aligned'] == 'True'),
            fit=int(ok), unchanged_fit=int(ok and phase in ('clear', 'return')),
            spurious=int(ok and phase in ('clear', 'return') and bool(flags)),
            moved=int(phase == 'move'), move_fit=int(phase == 'move' and ok),
            both=int(phase == 'move' and ok and {'e2', 'e4'} <= flags),
            exact=int(phase == 'move' and ok and flags == {'e2', 'e4'}),
            core=int(core), core_fit=int(core and ok),
            covered=int(core and ok and spec[6] in flags)))
    return counts, delays


def main():
    intervals, trials, totals, failures = [], [], {}, []
    number = Counter()
    for suffix, spec in TRIALS.items():
        key = 'lab-20261227-' + suffix
        raw = Path('data/experiments') / key
        meta = json.loads((raw / 'experiment.json').read_text())
        assert meta['id'] == key and not meta['stopped_early'] and meta['seconds'] == 30
        test, n = meta['test'], meta['frames']
        number[test] += 1
        take = number[test]
        with (raw / 'frames.csv').open() as f:
            times = [float(r['elapsed_s']) for r in csv.DictReader(f)]
        assert len(times) == n and all(x < y for x, y in zip(times, times[1:]))
        versions = {}
        for path in sorted((OUT / 'experiments' / key).glob('analysis-*/analysis.json')):
            info = json.loads(path.read_text())
            opts = info['options']
            if (info['id'] == key and opts['reference'] == 0 and opts['region'] == 'whole'
                    and set(opts['tools']) == {'motion', 'squares', 'edge', 'pilot'}):
                versions[opts['alignment']] = path.parent
        pilot = None
        for mode in ('updated', 'fixed'):
            folder = versions[mode]
            with (folder / 'scores.csv').open() as f:
                rows = list(csv.DictReader(f))
            assert len(rows) == n and all(int(r['frame']) == i and
                abs(float(r['seconds']) - times[i]) < 1e-5 for i, r in enumerate(rows))
            current = [r['pilot_clear'] for r in rows]
            assert pilot is None or pilot == current
            pilot = current
            base = dict(test=test, take=take, mode=mode, recording=key, version=folder.name)
            trial = Counter()
            loads = []
            for phase, a, b in windows(test, spec, n, take):
                assert 0 <= a <= b < n
                part = rows[a:b+1]
                scores, delays = measure(part, phase, spec)
                trial.update(scores)
                if phase != 'blocked':
                    loads.extend(len(r['candidates'].split()) for r in part if r['lighting_ok'] == 'True')
                intervals.append(dict(**base, phase=phase, start=a, end=b,
                                      start_s=times[a], end_s=times[b], **scores, **delays))
                for gate in ('edge', 'pilot'):
                    if mode == 'fixed' and gate == 'pilot':
                        continue
                    errors = [r for r in part if (r[gate + '_clear'] == 'True') == (phase == 'blocked')]
                    if errors:
                        failures.append(dict(**base, phase=phase, gate=gate, count=len(errors),
                                             first=errors[0]['frame'], last=errors[-1]['frame'],
                                             frames=' '.join(r['frame'] for r in errors)))
            trial['excluded'] = n - trial['frames']
            loads.sort()
            trial_load = dict(median=median(loads), p95=loads[(95*len(loads)-1)//100],
                              worst=max(loads))
            trials.append(dict(**base, **trial_load, probe=' '.join(map(str, spec[4:])) if spec else '', **trial))
            for group in (test, 'all'):
                totals.setdefault((group, mode), Counter()).update(trial)
    assert len(number) == 7 and set(number.values()) == {3}
    save('intervals', intervals)
    save('recordings', trials)
    save('summary', [dict(test=test, mode=mode, **counts) for (test, mode), counts in totals.items()])
    save('failures', failures)


if __name__ == '__main__':
    main()
