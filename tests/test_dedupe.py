import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scrapers' / 'transferable'))
import update as TR


def job(i, city, site='Reed', title='Trainee Business Analyst', employer='ITOL Recruit', expires=''):
    return dict(id=f'{site}:{i}', title=title, employer=employer, city=city, site=site, url=f'https://x/{i}', salary='£30,000', posted='2026-12-01', expires=expires)


def test_same_role_in_many_towns_becomes_one_with_every_place():
    out = TR.merge_copies([job(1, 'Leeds'), job(2, 'London'), job(3, 'Bristol'), job(4, 'London')])
    assert len(out) == 1
    assert out[0]['id'] == 'Reed:1'
    assert out[0]['places'] == [['Bristol', 'https://x/3'], ['Leeds', 'https://x/1'], ['London', 'https://x/2']]
    assert out[0]['also'] == ['Reed:2', 'Reed:3', 'Reed:4']


def test_employer_board_copy_wins_over_reed():
    out = TR.merge_copies([job(1, 'Leeds'), job(9, 'London', site='Greenhouse', employer='ITOL Recruit Ltd')])
    assert len(out) == 1 and out[0]['site'] == 'Greenhouse'


def test_different_titles_or_employers_stay_apart():
    out = TR.merge_copies([job(1, 'Leeds'), job(2, 'Leeds', title='Data Analyst'), job(3, 'Leeds', employer='Aldi')])
    assert len(out) == 3
    assert all('places' not in j for j in out)


def test_single_city_role_has_no_places_list():
    assert 'places' not in TR.merge_copies([job(1, 'Leeds')])[0]


def test_expired_listings_are_dropped():
    assert TR.is_open(job(1, 'Leeds', expires='2026-12-05'), '2026-12-06') is False
    assert TR.is_open(job(1, 'Leeds', expires='2026-12-06'), '2026-12-06') is True
    assert TR.is_open(job(1, 'Leeds'), '2026-12-06') is True


def test_reed_expiry_date_is_read():
    assert TR.iso('06/01/2027') == '2027-01-06'
