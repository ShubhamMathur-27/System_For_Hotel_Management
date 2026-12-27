import pytest

from app.ai import answer_checker

NAMES = ["Grand Delhi Palace", "Delhi Palace", "Sea View", "Hill Top"]


def test_answer_with_exactly_one_listed_hotel_is_accepted():
    assert answer_checker.find_hotel("I suggest Sea View because guests love it.", NAMES) == "Sea View"


def test_case_does_not_matter():
    assert answer_checker.find_hotel("try SEA VIEW", NAMES) == "Sea View"


def test_longest_name_wins_over_a_shorter_name_inside_it():
    assert answer_checker.find_hotel("Grand Delhi Palace is great", NAMES) == "Grand Delhi Palace"


def test_unknown_hotel_is_rejected():
    assert answer_checker.find_hotel("Go to the Taj Mahal Hotel", NAMES) is None


def test_two_different_hotels_are_rejected():
    assert answer_checker.find_hotel("Sea View or Hill Top, both fine", NAMES) is None


@pytest.mark.parametrize("bad", ["", "   ", None, "x" * 2001, "Sea View \x00"])
def test_empty_long_or_odd_answers_are_rejected(bad):
    assert answer_checker.find_hotel(bad, NAMES) is None


def test_no_hotels_means_no_answer():
    assert answer_checker.find_hotel("Sea View", []) is None
