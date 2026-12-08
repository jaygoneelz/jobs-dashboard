import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scrapers' / 'transferable'))
import update as TR


def test_rows_keep_a_clean_slice_of_the_advert():
    r = TR.row('gh', 1, 'Data Analyst', 'Acme', 'London (UK)', 'https://x/1', '2026-12-01', text='<p>We need <b>SQL</b> &amp; Python.</p>' + ' word' * 600)
    assert r['_text'].startswith('We need SQL & Python.')
    assert len(r['_text']) <= 1500 and '<' not in r['_text']


def test_public_rows_never_carry_the_text():
    r = TR.row('gh', 1, 'Data Analyst', 'Acme', 'London (UK)', 'https://x/1', '2026-12-01', text='Long advert')
    assert '_text' not in TR.public(r) and TR.public(r)['title'] == 'Data Analyst'


def test_requirements_are_read_from_the_whole_advert():
    text = 'About us. ' * 300 + 'You will need at least 5 years of experience in analytics. We are unable to offer visa sponsorship.'
    r = TR.public(TR.row('gh', 1, 'Data Analyst', 'Acme', 'London (UK)', 'https://x/1', '2026-12-01', text=text))
    assert r['req'] == {'years': 5, 'no_sponsor': True}


def test_rows_without_stated_requirements_carry_none():
    r = TR.public(TR.row('gh', 1, 'Data Analyst', 'Acme', 'London (UK)', 'https://x/1', '2026-12-01', text='Join our team.'))
    assert 'req' not in r
