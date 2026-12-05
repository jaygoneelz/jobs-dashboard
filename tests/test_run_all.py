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
