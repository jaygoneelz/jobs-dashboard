import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scrapers' / 'transferable'))
import update as TR

sys.path.insert(0, str(ROOT / 'scrapers'))
import jobs_ac_uk as ACUK

PAGE = (ROOT / 'tests' / 'fixtures' / 'jobs_ac_uk_search.html').read_text(encoding='utf-8')
TODAY = date(2026, 12, 22)


def cards():
    found, empty = TR.acuk_cards(PAGE, TODAY)
    assert not empty
    return {c['title']: c for c in found}


def test_parser_reads_every_card_once():
    found, _ = TR.acuk_cards(PAGE, TODAY)
    assert len(found) == 19
    assert len({c['advert_id'] for c in found}) == 19


def test_parser_extracts_the_fields():
    c = cards()['Realtime Software Developer']
    assert c['advert_id'] == '1096060'
    assert c['url'] == 'https://www.jobs.ac.uk/job/DTV632/realtime-software-developer'
    assert c['employer'] == 'University of Glasgow'
    assert c['department'] == 'University Services - Information Services'
    assert c['location'] == 'Glasgow'
    assert c['salary'].startswith('£41,885 to £46,970 per annum')


def test_dates_cross_the_year_boundary():
    c = cards()['Realtime Software Developer']
    assert c['posted'] == '2026-12-03'
    assert c['closes'] == '2027-01-05'


@pytest.mark.parametrize('day,month,today,posted', [
    ('03', 'Dec', date(2026, 12, 22), '2026-12-03'),
    ('30', 'Dec', date(2027, 1, 3), '2026-12-30'),
    ('02', 'Jan', date(2027, 1, 3), '2027-01-02'),
])
def test_posted_is_on_or_before_today(day, month, today, posted):
    assert ACUK.parse_date(f'{day} {month}', today) == posted


@pytest.mark.parametrize('closes,posted,expected', [
    ('05 Jan', '2026-12-03', '2027-01-05'),
    ('19 Dec', '2026-12-03', '2026-12-19'),
    ('10 Feb', '2027-01-02', '2027-02-10'),
])
def test_closing_is_on_or_after_posted(closes, posted, expected):
    assert ACUK.parse_date(closes, date.fromisoformat(posted), after=True) == expected


def test_rows_keep_the_schema_and_drop_overseas_and_academic_posts():
    rows = {r['title']: r for r in TR.acuk_rows(cards().values())}
    g = rows['Realtime Software Developer']
    assert g['id'] == 'jobs.ac.uk/1096060'
    assert g['site'] == 'jobs.ac.uk' and g['board'] == 'jobs.ac.uk'
    assert g['city'] == 'Glasgow' and g['family'] == 'software-dev'
    assert g['salary'] == '£41,885–£46,970' and g['salary_min'] == 41885
    assert (g['posted'], g['expires']) == ('2026-12-03', '2027-01-05')
    titles = set(rows)
    assert not [t for t in titles if cards()[t]['location'] in ('Suzhou', 'Suzhou, Taicang', 'Riyadh', 'Hong Kong')]
    assert not [t for t in titles if TR.ACUK_SKIP_TITLE.search(t)]


def test_overseas_campus_dropped_even_with_a_matching_title():
    c = dict(cards()['Realtime Software Developer'], advert_id='1', location='Suzhou, Taicang')
    assert TR.acuk_rows([c]) == []
    for place in ('Doha', 'Riyadh', 'Hong Kong', 'Kuala Lumpur', 'Astana', 'Dubai', 'Munster', 'Manama, Bahrain'):
        assert TR.acuk_rows([dict(c, location=place)]) == [], place
    assert TR.acuk_rows([dict(c, location='Belfast, Northern Ireland')])


@pytest.mark.parametrize('title', ['Lecturer in Games Technology', 'Professor of Computer Graphics', 'PhD Studentship: Building 3D Games',
                                   'Immersive Media Technician', 'Teaching Fellow in Game Development', 'Head of Digital Development',
                                   'Director of Immersive Technologies', 'Marie Skłodowska-Curie Doctoral Network Researcher'])
def test_academic_and_leadership_titles_dropped(title):
    c = dict(cards()['Realtime Software Developer'], title=title)
    assert TR.acuk_rows([c]) == []


def test_uk_lecturer_on_the_page_is_dropped():
    c = cards()['Lecturer in Organisational Behaviour']
    assert c['location'] == 'Reading'
    assert TR.acuk_rows([c]) == []


def test_empty_results_are_not_a_parse_failure():
    found, empty = TR.acuk_cards('<html><h2>No Results</h2><p>Why are there no results?</p></html>', TODAY)
    assert found == [] and empty


def test_a_page_with_no_cards_and_no_message_is_a_parse_failure():
    found, empty = TR.acuk_cards('<html><div class="new-layout">jobs</div></html>', TODAY)
    assert found == [] and not empty


def test_run_reports_parse_failures_and_dedupes(monkeypatch):
    calls = []

    def fake_fetch(url, accept=None, headers=None, **k):
        calls.append(url)
        assert 'Mozilla' in headers['User-Agent']
        return PAGE if 'immersive' in url else '<html><div class="new-layout"></div></html>'

    monkeypatch.setattr(TR, 'fetch', fake_fetch)
    monkeypatch.setattr(TR.time, 'sleep', lambda s: None)
    monkeypatch.setattr(TR, 'ACUK_QUERIES', ['immersive', 'immersive', 'virtual reality'])
    jobs, n_calls, broken = TR.run_acuk(today=TODAY)
    assert n_calls == len(calls) == 3
    assert broken == ['virtual reality']
    ids = [j['id'] for j in jobs]
    assert len(ids) == len(set(ids)) and 'jobs.ac.uk/1096060' in ids
    assert all('startIndex=1' in u for u in calls)


@pytest.mark.parametrize('title,family', [
    ('Realtime Software Developer', 'software-dev'), ('Research Software Engineer', 'software-dev'),
    ('Visualisation Developer', 'software-dev'), ('Data Visualization Developer', 'software-dev'),
    ('Digital Twin Developer', 'software-dev'), ('Digital Twin Engineer', 'software-dev'),
    ('Creative Technologist', 'game-dev'), ('Immersive Technologies Developer', 'game-dev'), ('Immersive Developer', 'game-dev'),
    ('AR Developer', 'game-dev'), ('Augmented Reality Developer', 'game-dev'), ('Virtual Reality Developer', 'game-dev'),
    ('Real-time Developer', 'game-dev'), ('Solar Developer', None),
])
def test_university_tech_titles_have_a_role_type(title, family):
    assert TR.family_of(title) == family


@pytest.mark.parametrize('title', ['Post-Doctoral Researcher in Software Engineering', 'Postdoctoral Research Software Engineer'])
def test_postdoctoral_roles_are_kept(title):
    assert not TR.ACUK_SKIP_TITLE.search(title)
