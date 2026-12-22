import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scrapers' / 'transferable'))
import update as TR

NHS = """<?xml version='1.0' encoding='UTF-8'?><nhsJobs><totalPages>1</totalPages><vacancyDetails><id>5765361</id>
<title>Junior Data Analyst</title><employer>NHS South Yorkshire Integrated Care Board</employer><type>Permanent</type>
<salary>£28392.00 to £31157.00</salary><closeDate>2026-12-16</closeDate><postDate>2026-12-02T14:35:07.34</postDate>
<url>https://beta.jobs.nhs.uk/candidate/jobadvert/D9133-2014</url><locations><location>Sheffield, S1 3FG</location></locations>
</vacancyDetails><vacancyDetails><id>99</id><title>Staff Nurse</title><employer>X Trust</employer><salary>£31,000</salary>
<closeDate>2026-12-20</closeDate><postDate>2026-12-01</postDate><url>https://beta.jobs.nhs.uk/candidate/jobadvert/1</url>
<locations><location>Leeds</location></locations></vacancyDetails></nhsJobs>"""

UNI = """<rss><channel><item><title><![CDATA[Data Analyst (FBS1234)]]></title>
<link>https://jobs.leeds.ac.uk/rss/click.aspx?ref=FBS1234</link><guid>https://jobs.leeds.ac.uk/rss/click.aspx?ref=FBS1234</guid>
<description><![CDATA[<p>Salary: £33,002 to £38,674 per annum. Join our analytics team.</p>]]></description>
<category><![CDATA[Professional]]></category><pubDate>Fri, 04 Dec 2026 00:00:00 GMT</pubDate></item>
<item><title><![CDATA[Research Fellow in Membrane Proteins (FBS9)]]></title><link>https://jobs.leeds.ac.uk/rss/click.aspx?ref=FBS9</link>
<description>x</description><pubDate>Fri, 04 Dec 2026 00:00:00 GMT</pubDate></item></channel></rss>"""


def test_nhs_roles_are_read_with_closing_date_and_salary(monkeypatch):
    monkeypatch.setattr(TR, 'fetch', lambda url, *a, **k: NHS)
    monkeypatch.setattr(TR, 'portal_queries', lambda: [('data', 'data analyst')])
    monkeypatch.setattr(TR.time, 'sleep', lambda s: None)
    jobs, calls = TR.run_nhs(pages=1)
    j = next(x for x in jobs if x['title'] == 'Junior Data Analyst')
    assert j['id'] == 'NHS Jobs:5765361' and j['site'] == 'NHS Jobs'
    assert j['city'] == 'Sheffield' and j['expires'] == '2026-12-16' and j['posted'] == '2026-12-02'
    assert j['salary'].startswith('£28,392') and j['salary_min'] == 28392
    assert all(x['title'] != 'Staff Nurse' for x in jobs), 'roles outside the role families are skipped'
    assert calls == 1


def test_university_feed_items_get_employer_city_and_clean_titles(monkeypatch):
    monkeypatch.setattr(TR, 'fetch', lambda url, *a, **k: UNI)
    jobs = list(TR.uni_feed({'name': 'University of Leeds', 'city': 'Leeds', 'feed': 'https://jobs.leeds.ac.uk/rss/rss.aspx'}))
    j = next(x for x in jobs if x)
    assert j['title'] == 'Data Analyst' and j['employer'] == 'University of Leeds' and j['city'] == 'Leeds'
    assert j['url'] == 'https://jobs.leeds.ac.uk/rss/click.aspx?ref=FBS1234' and j['posted'] == '2026-12-04'
    assert j['salary'].startswith('£33,002')
    assert j['id'] == 'University:jobs.leeds.ac.uk/FBS1234'


def test_feeds_report_each_source_and_survive_failures(monkeypatch):
    monkeypatch.setattr(TR, 'run_nhs', lambda pages=2: ([{'id': 'NHS Jobs:1'}], 4))
    monkeypatch.setattr(TR, 'UNIVERSITIES', [{'name': 'A', 'city': 'Leeds', 'feed': 'https://a'}, {'name': 'B', 'city': 'York', 'feed': 'https://b'}])

    def uni(u):
        if u['name'] == 'B':
            raise RuntimeError('timeout')
        yield {'id': 'University:a/1'}
    monkeypatch.setattr(TR, 'uni_feed', uni)
    monkeypatch.setattr(TR, 'run_acuk', lambda: ([{'id': 'jobs.ac.uk/1'}], 14, []))
    monkeypatch.setattr(TR.time, 'sleep', lambda s: None)
    jobs, rows, failed = TR.run_feeds()
    assert {j['id'] for j in jobs} == {'NHS Jobs:1', 'University:a/1', 'jobs.ac.uk/1'}
    assert dict(name='NHS Jobs', status='ok', roles=1, calls=4) in rows
    assert any(r['name'] == 'Universities' and r['roles'] == 1 and 'B' in r['failed'] for r in rows)
    assert dict(name='jobs.ac.uk', status='ok', roles=1, calls=14) in rows
    assert failed == set()


def test_jobs_ac_uk_failures_are_reported(monkeypatch):
    monkeypatch.setattr(TR, 'run_nhs', lambda pages=2: ([], 1))
    monkeypatch.setattr(TR, 'UNIVERSITIES', [])
    monkeypatch.setattr(TR, 'run_acuk', lambda: ([], 14, list(TR.ACUK_QUERIES)))
    jobs, rows, failed = TR.run_feeds()
    row = next(r for r in rows if r['name'] == 'jobs.ac.uk')
    assert row['status'].startswith('error: parse failure') and row['roles'] == 0
    assert {'jobs.ac.uk'}.issubset(failed)

    def down():
        raise RuntimeError('HTTP Error 503')
    monkeypatch.setattr(TR, 'run_acuk', down)
    jobs, rows, failed = TR.run_feeds()
    assert next(r for r in rows if r['name'] == 'jobs.ac.uk')['status'].startswith('error: ') and {'jobs.ac.uk'}.issubset(failed)


def test_university_list_is_real():
    assert len(TR.UNIVERSITIES) >= 20
    assert all(u['feed'].startswith('https://') and u['city'] for u in TR.UNIVERSITIES)


def test_internal_only_roles_are_left_out(monkeypatch):
    feed = UNI.replace('Data Analyst (FBS1234)', 'Senior Business Analyst (Fixed Term, Internal Only)')
    monkeypatch.setattr(TR, 'fetch', lambda url, *a, **k: feed)
    jobs = [j for j in TR.uni_feed({'name': 'U', 'city': 'Leeds', 'feed': 'https://jobs.leeds.ac.uk/rss/rss.aspx'}) if j]
    assert all('Internal' not in j['title'] for j in jobs)
