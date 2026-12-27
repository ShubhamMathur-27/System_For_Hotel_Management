from datetime import date, time

import pytest

from app.errors import ValidationError
from app.utils import clock
from app.utils.dates import (format_date, is_weekend_night, list_nights, nights_between,
                             parse_date, parse_time)


def test_parse_date_good():
    assert parse_date("2026-12-25") == date(2026, 12, 25)
    assert parse_date(" 2026-12-25 ") == date(2026, 12, 25)


def test_parse_date_leap_year():
    assert parse_date("2028-02-29") == date(2028, 2, 29)
    with pytest.raises(ValidationError):
        parse_date("2026-02-29")


@pytest.mark.parametrize("text", ["2026-02-30", "2026-13-01", "2026-2-3", "26-01-01",
                                  "25/12/2026", "", "abc", "0000-01-01", "2026-12-25 10:00"])
def test_parse_date_bad(text):
    with pytest.raises(ValidationError):
        parse_date(text)


def test_format_date():
    assert format_date(date(2026, 1, 5)) == "2026-01-05"


def test_parse_time():
    assert parse_time("12:01") == time(12, 1)
    assert parse_time("9:05") == time(9, 5)


@pytest.mark.parametrize("text", ["25:00", "12:60", "12.30", "", "noon", "12:1"])
def test_parse_time_bad(text):
    with pytest.raises(ValidationError):
        parse_time(text)


def test_nights_between():
    assert nights_between(date(2026, 1, 10), date(2026, 1, 13)) == 3
    assert nights_between(date(2026, 1, 10), date(2026, 1, 10)) == 0


def test_list_nights_excludes_checkout_day():
    nights = list_nights(date(2026, 1, 10), date(2026, 1, 13))
    assert nights == [date(2026, 1, 10), date(2026, 1, 11), date(2026, 1, 12)]


def test_list_nights_across_year_change():
    nights = list_nights(date(2026, 12, 31), date(2027, 1, 2))
    assert nights == [date(2026, 12, 31), date(2027, 1, 1)]


def test_weekend_nights_are_friday_and_saturday():
    assert is_weekend_night(date(2026, 12, 25)) is True    # Friday
    assert is_weekend_night(date(2026, 12, 26)) is True    # Saturday
    assert is_weekend_night(date(2026, 12, 24)) is False   # Thursday
    assert is_weekend_night(date(2026, 12, 27)) is False   # Sunday


def test_fake_clock(fake_clock):
    from datetime import datetime
    fake_clock(datetime(2026, 5, 1, 12, 1, 0))
    assert clock.today() == date(2026, 5, 1)
    assert clock.now_text() == "2026-05-01 12:01:00"
