import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scrapers' / 'transferable'))
import update as TR


def test_portals_skip_without_key():
    jobs, portals, failed = TR.run_portals(None)
    assert jobs == [] and failed == set()
    assert portals == [dict(name='Reed', status='skipped (no key)', roles=0)]


def test_portals_collect_reed_jobs(monkeypatch):
    monkeypatch.setattr(TR, 'run_reed', lambda key: ([{'id': 'Reed:1'}, {'id': 'Reed:2'}], 3))
    jobs, portals, failed = TR.run_portals('k')
    assert [j['id'] for j in jobs] == ['Reed:1', 'Reed:2']
    assert portals == [dict(name='Reed', status='ok', roles=2, calls=3)]


def test_portal_error_is_recorded_not_raised(monkeypatch):
    def boom(key):
        raise RuntimeError('rate limited')
    monkeypatch.setattr(TR, 'run_reed', boom)
    jobs, portals, failed = TR.run_portals('k')
    assert jobs == [] and failed == {'Reed'}
    assert portals[0]['status'].startswith('error: rate limited')


def test_norm_name_drops_legal_words():
    assert TR.norm_name('The Economist Newspaper Limited') == 'economist newspaper'
    assert TR.norm_name('Atnahs Pharma UK Ltd T/A Pharmanovia') == 'pharmanovia'
