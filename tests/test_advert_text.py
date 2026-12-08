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
