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
