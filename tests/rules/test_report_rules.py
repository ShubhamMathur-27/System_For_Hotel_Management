"""Report rules: month limits, nights inside a month, occupancy percent, safe CSV cells."""
from datetime import date

import pytest

from app.errors import ValidationError
from app.rules import export_rules, report_rules
from app.utils.dates import parse_month


def test_parse_month_gives_first_day():
    assert parse_month("2026-03") == date(2026, 3, 1)
    assert parse_month(" 2026-12 ") == date(2026, 12, 1)


@pytest.mark.parametrize("text", ["2026-13", "2026-00", "abcd", "", "2026", "2026-3", "26-03",
                                  "2026-03-01", "0000-01"])
def test_parse_month_refuses_bad_text(text):
    with pytest.raises(ValidationError):
        parse_month(text)


def test_month_limits():
    assert report_rules.month_limits(date(2026, 3, 1)) == (date(2026, 3, 1), date(2026, 4, 1))
    assert report_rules.month_limits(date(2026, 12, 1)) == (date(2026, 12, 1), date(2027, 1, 1))


@pytest.mark.parametrize("first_day,days", [
    (date(2026, 1, 1), 31), (date(2026, 2, 1), 28), (date(2028, 2, 1), 29),
    (date(2026, 4, 1), 30)])
def test_days_in_month(first_day, days):
    assert report_rules.days_in_month(first_day) == days


def test_stay_inside_month_counts_all_nights():
    start, end = report_rules.month_limits(date(2026, 3, 1))
    assert report_rules.nights_inside(date(2026, 3, 10), date(2026, 3, 13), start, end) == 3


def test_stay_crossing_two_months_counts_only_inside_nights():
    march = report_rules.month_limits(date(2026, 3, 1))
    april = report_rules.month_limits(date(2026, 4, 1))
    stay = (date(2026, 3, 30), date(2026, 4, 3))      # nights 30, 31 March and 1, 2 April
    assert report_rules.nights_inside(*stay, *march) == 2
    assert report_rules.nights_inside(*stay, *april) == 2


def test_stay_outside_month_counts_zero():
    start, end = report_rules.month_limits(date(2026, 3, 1))
    assert report_rules.nights_inside(date(2026, 2, 20), date(2026, 2, 25), start, end) == 0
    assert report_rules.nights_inside(date(2026, 4, 1), date(2026, 4, 3), start, end) == 0
    assert report_rules.nights_inside(date(2026, 2, 27), date(2026, 3, 1), start, end) == 0


def test_occupancy_empty_month_is_zero():
    assert report_rules.occupancy_tenths(0, 8, 31) == 0


def test_occupancy_full_month_is_hundred_percent():
    assert report_rules.occupancy_tenths(8 * 31, 8, 31) == 1000


def test_occupancy_rounds_to_one_decimal():
    assert report_rules.occupancy_tenths(1, 8, 30) == 4        # 0.4166 % -> 0.4
    assert report_rules.occupancy_tenths(3, 8, 31) == 12       # 1.2096 % -> 1.2


def test_occupancy_with_no_rooms_is_zero():
    assert report_rules.occupancy_tenths(5, 0, 30) == 0


def test_format_percent():
    assert report_rules.format_percent(0) == "0.0%"
    assert report_rules.format_percent(1000) == "100.0%"
    assert report_rules.format_percent(125) == "12.5%"


@pytest.mark.parametrize("text", ["=1+1", "+5", "-5", "@SUM(A1)", "\tcmd", "\rcmd"])
def test_safe_cell_blocks_formulas(text):
    assert export_rules.safe_cell(text) == "'" + text


def test_safe_cell_keeps_normal_text():
    assert export_rules.safe_cell("Ravi Kumar") == "Ravi Kumar"
    assert export_rules.safe_cell("Smith, John \"JJ\"") == "Smith, John \"JJ\""
    assert export_rules.safe_cell("") == ""
    assert export_rules.safe_cell(None) == ""


@pytest.mark.parametrize("paise,text", [(0, "0.00"), (5, "0.05"), (123450, "1234.50"),
                                        (-50000, "-500.00"), (None, "")])
def test_plain_rupees(paise, text):
    assert export_rules.plain_rupees(paise) == text
