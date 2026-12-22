import csv, importlib.util, os, sys, tempfile
from pathlib import Path

import pytest

EU = Path(__file__).resolve().parent.parent / 'scrapers' / 'eu'
os.environ.setdefault('JD_DATA_DIR', tempfile.mkdtemp())
sys.path.insert(0, str(EU))


def load(name):
    spec = importlib.util.spec_from_file_location(f'eu_dk_{name}', EU / f'{name}.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


SC = load('scrape')
UP = load('update')
DK = UP.THRESHOLDS['countries']['Denmark']


@pytest.mark.parametrize('place', ['Copenhagen, Denmark', 'København K', 'Kobenhavn', 'Aarhus C', 'Odense', 'Aalborg',
                                   'Kongens Lyngby', 'Frederiksberg', 'Danmark', 'Remote - Denmark'])
def test_danish_places_are_denmark(place):
    assert SC.country_of(place) == 'Denmark'


def test_denmark_code_and_other_countries_unchanged():
    assert SC.CODES['dk'] == 'Denmark'
    assert SC.country_of('Berlin, Germany') == 'Germany'
    assert SC.country_of('Dublin') == 'Ireland'
    assert SC.country_of('Danville, Virginia') == ''


def test_thresholds_in_dkk_with_euro_conversions():
    assert (DK['annual_dkk'], DK['standard_annual_dkk'], DK['supplementary_annual_dkk']) == (322000, 552000, 446000)
    rate = DK['eur_rate']
    assert DK['annual_eur'] == round(322000 / rate, 2)
    assert DK['standard_annual_eur'] == round(552000 / rate, 2)
    assert DK['supplementary_annual_eur'] == round(446000 / rate, 2)
    assert 'nyidanmark.dk' in DK['source'] and DK['checked']


def eur(dkk):
    return round(dkk / DK['eur_rate'])


def test_threshold_check_uses_the_collective_agreement_floor():
    assert UP.threshold_check({'Country': 'Denmark', 'Salary EUR (annual min)': eur(330000)}) == 'Meets threshold'
    assert UP.threshold_check({'Country': 'Denmark', 'Salary EUR (annual min)': eur(310000)}) == 'Borderline'
    assert UP.threshold_check({'Country': 'Denmark', 'Salary EUR (annual min)': eur(250000)}) == 'Below threshold'
    assert UP.threshold_check({'Country': 'Denmark', 'Salary EUR (annual min)': None}) == 'No salary in ad'


def test_existing_threshold_checks_unchanged():
    assert UP.threshold_check({'Country': 'Germany', 'Salary EUR (annual min)': 50000}) == 'Meets threshold'
    assert UP.threshold_check({'Country': 'Finland', 'Salary EUR (annual min)': 45000}) == 'Borderline'


@pytest.mark.parametrize('text,annual_dkk', [
    ('Salary: DKK 45.000 per month plus pension', 540000),
    ('Løn: 600.000 kr. årligt', 600000),
    ('We pay 38,000 DKK/month', 456000),
    ('kr. 50.000 om måneden', 600000),
])
def test_danish_salaries_are_read_and_converted(text, annual_dkk):
    label, annual = SC.salary_dkk(text)
    assert label and annual == round(annual_dkk / SC.DKK_PER_EUR)


def test_danish_salary_ignores_non_pay_amounts():
    assert SC.salary_dkk('We raised DKK 300 million in funding') == ('', None)
    assert SC.salary_dkk('No pay mentioned') == ('', None)


@pytest.mark.parametrize('text', [
    'The position is covered by a collective agreement.',
    'Stillingen er omfattet af overenskomst med PROSA.',
    'We are a SIRI-certified employer.',
    'As a certified employer under the new scheme we can hire from 16 countries.',
])
def test_danish_ad_cues_are_a_positive_signal(text):
    assert SC.dk_signal(text) == SC.DK_CONFIRMED


@pytest.mark.parametrize('text', ['Great Unity developer, AWS certified a plus.', 'We offer lunch and pension.', ''])
def test_otherwise_certification_unconfirmed(text):
    assert SC.dk_signal(text) == SC.DK_UNCONFIRMED


def test_visa_signal_for_denmark_never_assumes():
    assert UP.visa_signal({'Country': 'Denmark', 'Employer': 'X', 'Visa': SC.DK_CONFIRMED}, None, None, 2026) == SC.DK_CONFIRMED
    assert UP.visa_signal({'Country': 'Denmark', 'Employer': 'X'}, None, None, 2026) == SC.DK_UNCONFIRMED


def test_job_records_keep_their_keys():
    src = {'employer': 'Studio ApS', 'type': 'Games studio'}
    r = SC.job(src, 'Greenhouse', 1, 'Gameplay Programmer', 'Copenhagen', 'Denmark', 'https://x', '2026-12-14',
               'Covered by a collective agreement. Salary DKK 45.000 per month.')
    assert r['Visa'] == SC.DK_CONFIRMED and r['Salary'] and r['Salary EUR (annual min)']
    for k in ('Title', 'Employer', 'City', 'Date Posted', 'Apply URL'):
        assert k in r
    de = SC.job(src, 'Greenhouse', 2, 'Gameplay Programmer', 'Berlin', 'Germany', 'https://x', '2026-12-14', 'Salary DKK 45.000 per month.')
    assert 'Visa' not in de and de['Salary'] == ''


@pytest.mark.parametrize('text,flag', [
    ('Du taler og skriver flydende dansk.', 'Danish required'),
    ('Fluent Danish is required for this role.', 'Danish required'),
    ('Vi søger en udvikler. Dine opgaver bliver at bygge spil.', 'Ad in Danish'),
    ('We are looking for an engineer in Copenhagen.', ''),
])
def test_danish_language_flag(text, flag):
    assert SC.language_flag(text) == flag


def test_danish_sources_listed():
    rows = [r for r in csv.DictReader(open(EU / 'sources.csv', encoding='utf-8')) if r['country'] == 'Denmark']
    assert len(rows) >= 5


def test_copenhagen_city_group():
    assert UP.city_group({'City': 'København K', 'Country': 'Denmark'}) == 'Copenhagen'
    assert UP.city_group({'City': 'Aarhus C', 'Country': 'Denmark'}) == 'Aarhus'


def test_greenhouse_office_lists_dont_make_foreign_copies_danish(monkeypatch):
    offices = [{'name': 'Copenhagen', 'location': 'Copenhagen, Denmark'}, {'name': 'London', 'location': 'London, United Kingdom'}]
    jobs = [{'id': 1, 'title': 'Data Analyst', 'location': {'name': 'London'}, 'offices': offices, 'absolute_url': 'https://x/1', 'content': ''},
            {'id': 2, 'title': 'Data Analyst', 'location': {'name': 'Copenhagen'}, 'offices': offices, 'absolute_url': 'https://x/2', 'content': ''},
            {'id': 3, 'title': 'Data Analyst', 'location': {'name': 'Remote'}, 'offices': offices, 'absolute_url': 'https://x/3', 'content': ''}]
    monkeypatch.setattr(SC, 'fetch', lambda *a, **k: __import__('json').dumps({'jobs': jobs}))
    got = SC.s_greenhouse({'ats_slug': 'x', 'employer': 'X'})
    assert [r['Job ID'] for r in got] == ['Greenhouse:2', 'Greenhouse:3']


@pytest.mark.parametrize('text', ['Om dig: du får jobba med spel. Vi söker en utvecklare.', 'Vi forventer at du snakker flytende norsk.'])
def test_swedish_and_norwegian_ads_are_not_danish(text):
    assert SC.language_flag(text) == ''
