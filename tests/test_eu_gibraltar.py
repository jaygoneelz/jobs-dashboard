import csv, importlib.util, json, os, sys, tempfile
from pathlib import Path

EU = Path(__file__).resolve().parent.parent / 'scrapers' / 'eu'
os.environ.setdefault('JD_DATA_DIR', tempfile.mkdtemp())
sys.path.insert(0, str(EU))


def load(name):
    spec = importlib.util.spec_from_file_location(f'eu_{name}', EU / f'{name}.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


SC = load('scrape')
UP = load('update')


def test_gibraltar_is_a_country():
    assert SC.CODES['gi'] == 'Gibraltar'
    assert SC.country_of('Gibraltar, GI') == 'Gibraltar'
    assert 'Gibraltar' in UP.THRESHOLDS['countries']


def test_gibraltar_sources_listed():
    rows = [r for r in csv.DictReader(open(EU / 'sources.csv', encoding='utf-8')) if r['country'] == 'Gibraltar']
    assert len(rows) >= 5


def test_no_euro_floor_for_gibraltar():
    assert UP.threshold_check({'Country': 'Gibraltar', 'Salary EUR (annual min)': 50000}) == ''


def test_gibraltar_visa_signal_names_the_work_permit():
    assert 'work permit' in UP.visa_signal({'Country': 'Gibraltar', 'Employer': 'X'}, None, None, 2026).lower()


def test_smartrecruiters_asks_for_gibraltar_roles_only(monkeypatch):
    seen = []
    monkeypatch.setattr(SC, 'fetch', lambda url, *a, **k: (seen.append(url), json.dumps({'content': []}))[1])
    SC.s_smartrecruiters({'ats_slug': 'entain', 'country': 'Gibraltar', 'employer': 'Entain'})
    assert 'country=gi' in seen[0]


def test_all_gibraltar_roles_kept_but_not_talent_pools():
    assert UP.in_scope({'Family': 'Operations & Projects', 'Country': 'Gibraltar', 'Title': 'Head of Sportsbook Strategy'})
    assert not UP.in_scope({'Family': 'People & Support', 'Country': 'Gibraltar', 'Title': 'Join our Talent Community!'})
    assert not UP.in_scope({'Family': 'Software Engineering', 'Country': 'Germany', 'Title': 'General application'})
    assert not UP.in_scope({'Family': 'Operations & Projects', 'Country': 'Germany', 'Title': 'Office Manager'})
