import pytest

from app.errors import ValidationError
from app.utils.money import format_rupees, parse_rupees, percent_of, rupees_to_paise


def test_rupees_to_paise():
    assert rupees_to_paise(500) == 50000


def test_format_rupees_normal():
    assert format_rupees(123450) == "Rs. 1,234.50"


def test_format_rupees_zero_and_small():
    assert format_rupees(0) == "Rs. 0.00"
    assert format_rupees(5) == "Rs. 0.05"


def test_format_rupees_large_and_negative():
    assert format_rupees(1_000_000_00) == "Rs. 1,000,000.00"
    assert format_rupees(-5000) == "-Rs. 50.00"


@pytest.mark.parametrize("text, expected", [
    ("500", 50000), ("1500.50", 150050), ("1,234", 123400), (" 10.5 ", 1050), ("0", 0),
])
def test_parse_rupees_good(text, expected):
    assert parse_rupees(text) == expected


@pytest.mark.parametrize("text", ["", "abc", "-5", "1.234", "1e3", "NaN", "Infinity", "10,", "1,23", ",100", "99999999999"])
def test_parse_rupees_bad(text):
    with pytest.raises(ValidationError):
        parse_rupees(text)


def test_percent_of_exact():
    assert percent_of(1_000_000, 10) == 100_000


def test_percent_of_rounds_half_up():
    assert percent_of(12345, 10) == 1235      # 1234.5 -> 1235
    assert percent_of(12344, 10) == 1234      # 1234.4 -> 1234


def test_percent_of_negative_percent():
    assert percent_of(300000, -10) == -30000


def test_percent_of_zero():
    assert percent_of(0, 12) == 0
    assert percent_of(1000, 0) == 0
