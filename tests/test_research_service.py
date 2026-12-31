import json

import pytest

from tools import research_service as service


def test_invalid_job_request_does_not_start_process(tmp_path, monkeypatch):
    monkeypatch.setattr(service, 'ROOT', tmp_path)
    monkeypatch.setattr(service, 'health', lambda: pytest.fail('invalid request reached health'))
    monkeypatch.setattr(service.subprocess, 'run', lambda *a, **k: pytest.fail('job started'))
    base = dict(action='start', operation='smoke', id='research-0123456789abcdef', seed=3, scale=4)
    for extra in ({'operation': 'arbitrary'}, {'seed': -1}, {'id': '../../escape'},
                  {'release': 'unknown'}, {'sampling': {'train_real': 2, 'train_synthetic': 0}},
                  {'stage_order': ['synthetic', 'synthetic']}):
        with pytest.raises(ValueError):
            service.run(base | extra)
    assert not list(tmp_path.rglob('*.json'))


def test_repeated_id_returns_existing_job_without_starting(tmp_path, monkeypatch):
    monkeypatch.setattr(service, 'ROOT', tmp_path)
    key = 'research-0123456789abcdef'
    folder = tmp_path/'jobs'
    folder.mkdir()
    data = dict(id=key, operation='smoke', seed=3, scale=4,
                dataset_release=None, sampling=None, stage_order=None)
    (folder/(key+'.json')).write_text(json.dumps(data))
    monkeypatch.setattr(service, 'record', lambda id: data)
    monkeypatch.setattr(service, 'health', lambda: pytest.fail('duplicate job reached health'))
    assert service.run(dict(action='start', operation='smoke', id=key, seed=3, scale=4)) == data
    with pytest.raises(ValueError, match='different parameters'):
        service.run(dict(action='start', operation='smoke', id=key, seed=9, scale=4))
