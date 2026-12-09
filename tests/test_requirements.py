import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scrapers'))
from requirements import requirements


def test_minimum_years():
    assert requirements('You will have 3+ years of commercial experience with Unity.')['years'] == 3
    assert requirements('Minimum of 5 years experience in a similar role')['years'] == 5
    assert requirements('At least two years’ professional experience')['years'] == 2
    assert requirements('3-5 years of hands-on experience building APIs')['years'] == 3
    assert requirements('2+ years with SQL and 6+ years overall industry experience')['years'] == 6


def test_years_that_are_not_requirements_are_ignored():
    assert requirements('We have 25 years of experience serving customers.')['years'] is None
    assert requirements('A 12 month fixed term contract, with 3 years funding.')['years'] is None
    assert requirements('Great graduate role, no experience needed.')['years'] is None


def test_sponsorship_and_right_to_work():
    assert requirements('Unfortunately we are unable to offer visa sponsorship for this role.')['no_sponsor'] is True
    assert requirements('Sponsorship is not available.')['no_sponsor'] is True
    assert requirements('Applicants must have the right to work in the UK.')['rtw'] is True
    assert requirements('We can offer sponsorship under the Skilled Worker route.')['no_sponsor'] is False
    assert requirements('We can offer sponsorship under the Skilled Worker route.')['sponsor_offered'] is True
    assert requirements('')['no_sponsor'] is False


def test_more_ways_adverts_say_no_sponsorship():
    for t in ['This role does not offer visa sponsorship.', 'We are unable to sponsor visas for this position.',
              'Applicants must already have the right to work in the UK without sponsorship.',
              'This position is not eligible for visa sponsorship.', 'We will not sponsor work visas.',
              'Unfortunately we are not able to offer sponsorship.']:
        assert requirements(t)['no_sponsor'], t


def test_adverts_that_offer_sponsorship_are_not_flagged():
    for t in ['We can sponsor visas for the right candidate.', 'Visa sponsorship is available for this role.',
              'We do not discriminate; sponsorship is available.']:
        r = requirements(t)
        assert not r['no_sponsor'] and r['sponsor_offered'], t


def test_right_to_work_wordings():
    assert requirements('You must have an existing right to work in the UK.')['rtw'] is True
    assert requirements('Candidates must hold a full right to work in the UK')['rtw'] is True


def test_right_to_work_regex_is_fast_on_repeated_words():
    import time
    text = 'You must have ' + 'a existing ' * 40 + 'visa.'
    start = time.perf_counter()
    requirements(text)
    assert time.perf_counter() - start < 0.5
