import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scrapers'))
import run_all

OK = "import os, json, pathlib\npathlib.Path(os.environ['JD_DATA_DIR'], 'jobs.json').write_text(json.dumps([{'id': 'new'}]))\n"
FAIL = "import sys\nsys.exit(1)\n"


def fake_repo(tmp, ok, fail, prior=None):
    for v in ok + fail:
        d = tmp / 'scrapers' / v
        d.mkdir(parents=True)
        (d / 'update.py').write_text(OK if v in ok else FAIL)
        data = tmp / 'docs' / 'data' / v
        data.mkdir(parents=True)
        (data / 'jobs.json').write_text(json.dumps([{'id': 'old'}]))
    if prior:
        status = {'updated_at': '', 'views': {v: {'ok': True, 'refreshed_at': t, 'error': ''} for v, t in prior.items()}}
        (tmp / 'docs' / 'data' / 'status.json').write_text(json.dumps(status))
    return tmp


def test_failed_view_keeps_old_data(tmp_path):
    root = fake_repo(tmp_path, ok=['scaleup', 'eu'], fail=['transferable'])
    before = (root / 'docs/data/transferable/jobs.json').read_text()
    status = run_all.main(root=root)
    assert status['views']['transferable']['ok'] is False
    assert status['views']['scaleup']['ok'] is True
    assert (root / 'docs/data/transferable/jobs.json').read_text() == before
    assert json.loads((root / 'docs/data/status.json').read_text()) == status


def test_failed_view_keeps_previous_refreshed_at(tmp_path):
    root = fake_repo(tmp_path, ok=['scaleup', 'eu'], fail=['transferable'],
                     prior={'transferable': '2026-12-04T05:41+00:00'})
    assert run_all.main(root=root)['views']['transferable']['refreshed_at'] == '2026-12-04T05:41+00:00'


def test_ok_view_gets_new_data_and_timestamp(tmp_path):
    root = fake_repo(tmp_path, ok=['scaleup', 'eu'], fail=['transferable'])
    status = run_all.main(root=root)
    assert json.loads((root / 'docs/data/eu/jobs.json').read_text()) == [{'id': 'new'}]
    assert status['views']['eu']['refreshed_at']


def test_running_one_view_keeps_the_others_status(tmp_path):
    root = fake_repo(tmp_path, ok=['scaleup', 'eu', 'transferable'], fail=[],
                     prior={'eu': '2026-12-04T05:41+00:00', 'transferable': '2026-12-04T05:41+00:00'})
    status = run_all.main(views=['scaleup'], root=root)
    assert set(status['views']) == {'scaleup', 'eu', 'transferable'}
    assert status['views']['eu']['refreshed_at'] == '2026-12-04T05:41+00:00'


def write_meta(root, view, meta):
    d = root / 'docs' / 'data' / view
    d.mkdir(parents=True, exist_ok=True)
    (d / 'meta.json').write_text(json.dumps(meta))


def test_problems_lists_failed_views_reed_and_many_failed_boards(tmp_path):
    write_meta(tmp_path, 'transferable', {'boards': {'total': 10, 'ok': 6, 'failed': list('abcd')}, 'portals': [{'name': 'Reed', 'status': 'error: 401'}], 'register': {}})
    write_meta(tmp_path, 'eu', {'boards_ok': 90, 'boards_failed': list('abc')})
    write_meta(tmp_path, 'scaleup', {'sources_ok': 2, 'sources_failed': ['x', 'y', 'z']})
    status = {'views': {'scaleup': {'ok': True}, 'transferable': {'ok': True}, 'eu': {'ok': False, 'error': 'exit 1'}}}
    p = run_all.problems(status, tmp_path)
    assert any('Europe' in x and 'exit 1' in x for x in p)
    assert any('Reed' in x and '401' in x for x in p)
    assert any('4 of 10' in x for x in p)
    assert any('register' in x.lower() for x in p)
    assert any('3 of 5' in x for x in p)
    assert not any('Europe' in x and 'boards' in x for x in p)


def test_no_problems_on_a_normal_day(tmp_path):
    write_meta(tmp_path, 'transferable', {'boards': {'total': 357, 'ok': 356, 'failed': ['a']}, 'portals': [{'name': 'Reed', 'status': 'ok'}], 'register': {'url': 'u'}})
    write_meta(tmp_path, 'eu', {'boards_ok': 85, 'boards_failed': list('abcdefghijklmn')})
    write_meta(tmp_path, 'scaleup', {'sources_ok': 24, 'sources_failed': ['Revolut Ltd']})
    status = {'views': {v: {'ok': True} for v in run_all.VIEWS}}
    assert run_all.problems(status, tmp_path) == []


def test_fingerprints_scaleup_and_eu_from_published_fields(tmp_path, monkeypatch):
    calls = {}
    monkeypatch.setattr(run_all.fingerprints, 'update', lambda d, items, e=None: calls.setdefault(Path(d).name, items) and 0)
    for v in ('scaleup', 'eu'):
        d = tmp_path / 'docs' / 'data' / v
        d.mkdir(parents=True)
        (d / 'jobs.json').write_text(json.dumps([{'Job ID': 'x1', 'Title': 'Game Designer', 'Family': 'Games', 'JD Snippet': 'Unity'}]))
    errors = run_all.fingerprint_views(tmp_path)
    assert errors == {}
    assert calls['eu'] == [('x1', 'Game Designer. Game Designer. Games. Unity')]


def test_problems_mentions_failed_fingerprints(tmp_path):
    write_meta(tmp_path, 'transferable', {'boards': {'total': 10, 'ok': 10, 'failed': []}, 'portals': [], 'register': {'url': 'u'}, 'fingerprints': 'failed: OSError'})
    status = {'views': {v: {'ok': True} for v in run_all.VIEWS}, 'fingerprint_errors': {'eu': 'failed: ValueError'}}
    p = run_all.problems(status, tmp_path)
    assert any('Transferable' in x and 'match' in x.lower() for x in p)
    assert any('Europe' in x and 'match' in x.lower() for x in p)
