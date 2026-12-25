from datetime import date

import pytest

from app.errors import ValidationError
from app.models.pricing import StayLimits
from app.rules import stay_rules

LIMITS = StayLimits(min_nights=1, max_nights=30)
IN = date(2026, 3, 10)


def out_after(nights):
    return date.fromordinal(IN.toordinal() + nights)


@pytest.mark.parametrize("nights", [1, 2, 30])
def test_allowed_night_counts(nights):
    stay_rules.check_stay(IN, out_after(nights), LIMITS)


@pytest.mark.parametrize("nights", [0, -1])
def test_checkout_not_after_checkin_refused(nights):
    with pytest.raises(ValidationError):
        stay_rules.check_stay(IN, out_after(nights), LIMITS)


def test_31_nights_refused():
    with pytest.raises(ValidationError):
        stay_rules.check_stay(IN, out_after(31), LIMITS)


def test_limits_come_from_settings_not_code():
    stay_rules.check_stay(IN, out_after(2), StayLimits(2, 2))
    with pytest.raises(ValidationError):
        stay_rules.check_stay(IN, out_after(1), StayLimits(2, 2))


def test_checkin_today_ok_yesterday_refused():
    stay_rules.check_check_in_not_past(date(2026, 3, 10), today=date(2026, 3, 10))
    with pytest.raises(ValidationError):
        stay_rules.check_check_in_not_past(date(2026, 3, 9), today=date(2026, 3, 10))


# ---------- check-in rule (BRL-10) ----------

def test_check_in_allowed_on_the_date_and_on_the_last_night():
    stay_rules.check_check_in_allowed(date(2026, 3, 10), date(2026, 3, 13), today=date(2026, 3, 10))
    stay_rules.check_check_in_allowed(date(2026, 3, 10), date(2026, 3, 13), today=date(2026, 3, 12))


def test_check_in_before_the_date_refused():
    with pytest.raises(ValidationError):
        stay_rules.check_check_in_allowed(date(2026, 3, 10), date(2026, 3, 13), today=date(2026, 3, 9))


@pytest.mark.parametrize("day", [13, 14])
def test_check_in_on_or_after_check_out_refused(day):
    with pytest.raises(ValidationError):
        stay_rules.check_check_in_allowed(date(2026, 3, 10), date(2026, 3, 13), today=date(2026, 3, day))
