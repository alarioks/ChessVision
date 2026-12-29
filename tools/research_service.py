"""Bounded M1 research controls exposed through the private publisher bridge."""
import json
from datetime import datetime, timezone
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path('.storage/research')
ENV = Path('.storage/research-venv')
GUILD_HOME = Path('.storage/research-guild')
PROJECT = Path('research')
PROJECT_PYTHON = Path.home() / 'Desktop/Programming/ChessVision/.venv/bin/python'
JOB = re.compile(r'research-[0-9a-f]{16}')


def tool(*args, env=None):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=15, env=env).stdout.strip()


def health():
    return dict(online=True, disk_gib=shutil.disk_usage('.').free // 1024**3,
                worker='ready', guild=tool(str(ENV/'bin/guild'), '--version'),
                tensorboard=tool(str(ENV/'bin/tensorboard'), '--version').splitlines()[-1],
                research_python=tool(str(ENV/'bin/python'), '--version'),
                project_python=tool(str(PROJECT_PYTHON), '--version'))


def record(key):
    if not isinstance(key, str) or not JOB.fullmatch(key):
        raise ValueError('Invalid research job ID')
    path = ROOT / 'jobs' / (key + '.json')
    if not path.is_file() or path.is_symlink():
        raise ValueError('Unknown research job')
    data = json.loads(path.read_text())
    unit = 'chessvision-' + key + '.service'
    state = tool('systemctl', '--user', 'show', unit, '-p', 'ActiveState', '-p', 'Result')
    data['unit'] = dict(line.split('=', 1) for line in state.splitlines() if '=' in line)
    data['checked_at'] = datetime.now(timezone.utc).isoformat()
    lines = tool('journalctl', '--user', '-u', unit, '-o', 'cat', '--no-pager', '-n', '40').splitlines()
    for line in reversed(lines):
        if line.startswith('{') and '"metric"' in line:
            result = json.loads(line)
            data['metric'] = result['metric']
            data['child_python'] = result['python']
            break
    data['state'] = ('running' if data['unit'].get('ActiveState') == 'active'
                     else 'complete' if data['unit'].get('Result') == 'success' and 'metric' in data
                     else 'failed')
    return data


def run(request):
    action = request.get('action')
    if action == 'health':
        return health()
    if action == 'list':
        return dict(jobs=[record(p.stem) for p in sorted((ROOT/'jobs').glob('research-*.json'))])
    if action == 'detail':
        return record(request.get('id'))
    if action != 'start':
        raise ValueError('Unknown research operation')
    if request.get('operation') != 'smoke':
        raise ValueError('Operation is not available')
    seed, scale = request.get('seed'), request.get('scale')
    if any(type(value) is not int or not 0 <= value <= 100 for value in (seed, scale)):
        raise ValueError('Seed and scale must be integers from 0 to 100')
    release = request.get('release')
    sampling = request.get('sampling')
    stage_order = request.get('stage_order')
    if release is not None:
        if not isinstance(release, str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,79}', release):
            raise ValueError('Invalid dataset release ID')
        if not Path('data/releases', release + '.dvc').is_file():
            raise ValueError('Unknown dataset release')
    if sampling is not None and (not isinstance(sampling, dict) or set(sampling) != {'train_real','train_synthetic'} or
                                 any(type(v) not in (int,float) or not 0 <= v <= 1 for v in sampling.values())):
        raise ValueError('Invalid sampling weights')
    if stage_order is not None and (not isinstance(stage_order, list) or not stage_order or
                                   any(type(stage) is not str or stage not in ('real', 'synthetic') for stage in stage_order) or
                                   len(stage_order) != len(set(stage_order))):
        raise ValueError('Invalid training stage order')
    key = request.get('id')
    if not isinstance(key, str) or not JOB.fullmatch(key):
        raise ValueError('Invalid research job ID')
    path = ROOT/'jobs'/(key+'.json')
    data = dict(id=key, operation='smoke', seed=seed, scale=scale,
                dataset_release=release, sampling=sampling, stage_order=stage_order)
    if path.exists():
        if json.loads(path.read_text()) != data:
            raise ValueError('Research job ID already has different parameters')
        return record(key)
    if len(list((ROOT/'jobs').glob('research-*.json'))) >= 100:
        raise ValueError('Research job limit reached')
    health()
    (ROOT/'jobs').mkdir(parents=True, exist_ok=True)
    GUILD_HOME.mkdir(parents=True, exist_ok=True)
    cmd = ['systemd-run', '--user', '--collect', '--unit=chessvision-' + key,
           '--working-directory=' + str(PROJECT.resolve()),
           '--setenv=GUILD_HOME=' + str(GUILD_HOME.resolve()),
           str((ENV/'bin/guild').resolve()), 'run', 'infrastructure:smoke',
           'seed=' + str(seed), 'scale=' + str(scale), '-y', '--no-gpus']
    path.write_text(json.dumps(data, sort_keys=True) + '\n')
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=20)
    except Exception:
        path.unlink()
        raise
    return record(key)


if __name__ == '__main__':
    import sys
    try:
        print(json.dumps(run(json.load(sys.stdin))))
    except Exception as exc:
        print(json.dumps({'error': str(exc)[:350]}))
        sys.exit(1)
