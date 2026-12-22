import importlib.util, os, sys, tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault('JD_DATA_DIR', tempfile.mkdtemp())
sys.path.insert(0, str(ROOT / 'scrapers'))
sys.path.insert(0, str(ROOT / 'scrapers' / 'transferable'))
import jobs_ac_uk as ACUK
import update as TR


def load_eu(name):
    sys.path.insert(0, str(ROOT / 'scrapers' / 'eu'))
    spec = importlib.util.spec_from_file_location(f'eu_ie_{name}', ROOT / 'scrapers' / 'eu' / f'{name}.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


EU = load_eu('scrape')
EU_UP = load_eu('update')
IRELAND_PAGE = (ROOT / 'tests' / 'fixtures' / 'jobs_ac_uk_ireland.html').read_text(encoding='utf-8')
SOURCE = next(s for s in EU.load_sources() if s['ats'] == 'JobsAcUk')


@pytest.mark.parametrize('place,city', [('Belfast, Northern Ireland', 'Belfast'), ('Derry, Northern Ireland, UK', 'Derry'),
                                        ('Northern Ireland', 'Northern Ireland')])
def test_northern_ireland_is_uk_in_transferable(place, city):
    assert TR.uk_city(place) == city


@pytest.mark.parametrize('place', ['Dublin, Ireland', 'Cork, Ireland', 'Ireland'])
def test_republic_of_ireland_is_not_uk(place):
    assert TR.uk_city(place) is None


def test_eu_scraper_does_not_file_northern_ireland_under_ireland():
    assert EU.country_of('Belfast, Northern Ireland') == ''
    assert EU.country_of('Galway, Ireland') == 'Ireland'
    assert EU.country_of('Dublin') == 'Ireland'


def test_jobs_ac_uk_ireland_source_is_listed():
    assert SOURCE['country'] == 'Ireland' and SOURCE['ats_slug'] == 'ireland'
    assert EU.HANDLERS['JobsAcUk'] is EU.s_jobsacuk


def fake_fetch(pages):
    calls = []

    def fetch(url, accept=None, headers=None, **k):
        calls.append(url)
        assert 'Mozilla' in headers['User-Agent'] and 'locationFacet' in url
        return pages.get(int(url.rsplit('startIndex=', 1)[1]), '<html><h2>No Results</h2></html>')
    return fetch, calls


def test_irish_listings_become_ireland_records(monkeypatch):
    fetch, calls = fake_fetch({1: IRELAND_PAGE})
    monkeypatch.setattr(EU, 'fetch', fetch)
    monkeypatch.setattr(EU.time, 'sleep', lambda s: None)
    rows = EU.s_jobsacuk(SOURCE)
    assert len(calls) == 2
    by = {r['Title']: r for r in rows}
    it = by['Senior IT Solutions Specialist – Power Platform']
    assert it['Employer'] == 'University of Galway' and it['Country'] == 'Ireland' and it['City'] == 'Galway'
    assert it['Job ID'].startswith('jobs.ac.uk:') and it['Apply URL'].startswith('https://www.jobs.ac.uk/job/')
    assert it['ATS'] == 'jobs.ac.uk' and it['Type'] == 'University'
    assert len(it['Date Posted']) == 10
    for k in ('Title', 'Employer', 'City', 'Date Posted', 'Apply URL'):
        assert k in it
    assert not [t for t in by if ACUK.SKIP_TITLE.search(t)]
    assert 'Full Professor in Politics' not in by and 'PhD Studentships: Various' not in by


def test_irish_listing_in_northern_ireland_is_skipped(monkeypatch):
    page = IRELAND_PAGE.replace('Galway', 'Belfast, Northern Ireland')
    fetch, _ = fake_fetch({1: page})
    monkeypatch.setattr(EU, 'fetch', fetch)
    monkeypatch.setattr(EU.time, 'sleep', lambda s: None)
    assert not [r for r in EU.s_jobsacuk(SOURCE) if 'Belfast' in r['City']]


def test_irish_listings_page_that_does_not_parse_is_an_error(monkeypatch):
    fetch, _ = fake_fetch({1: '<html><div class="new-layout"></div></html>'})
    monkeypatch.setattr(EU, 'fetch', fetch)
    with pytest.raises(RuntimeError, match='parse failure'):
        EU.s_jobsacuk(SOURCE)


def test_irish_listings_stop_at_the_last_page(monkeypatch):
    fetch, calls = fake_fetch({1: IRELAND_PAGE, 26: IRELAND_PAGE, 51: IRELAND_PAGE, 76: IRELAND_PAGE, 101: IRELAND_PAGE, 126: IRELAND_PAGE, 151: IRELAND_PAGE})
    monkeypatch.setattr(EU, 'fetch', fetch)
    monkeypatch.setattr(EU.time, 'sleep', lambda s: None)
    EU.s_jobsacuk(SOURCE)
    assert len(calls) == ACUK.MAX_PAGES


def test_jobs_ac_uk_rows_are_labelled_and_kept_when_the_site_fails():
    status = [{'Employer': SOURCE['employer'], 'Country': 'Ireland', 'ATS': 'JobsAcUk', 'Status': 'error: HTTP 503'}]
    prev = {'jobs.ac.uk:1': {'Job ID': 'jobs.ac.uk:1', 'Employer': 'University of Galway', 'ATS': 'jobs.ac.uk', 'Last Seen': EU_UP.TODAY}}
    assert EU_UP.carried_over(prev, status, rows=[]) == [dict(prev['jobs.ac.uk:1'], Stale=True)]
    assert EU_UP.source_label({'ATS': 'jobs.ac.uk'}) == 'jobs.ac.uk'
    assert EU_UP.source_label({'ATS': 'Greenhouse'}) == 'Company careers site'
