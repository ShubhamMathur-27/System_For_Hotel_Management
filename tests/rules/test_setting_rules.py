import pytest

from app.errors import ValidationError
from app.rules import setting_rules

CURRENT = {"refund_full_days": "7", "refund_half_days": "2", "min_nights": "1", "max_nights": "30"}


@pytest.mark.parametrize("key, text, expected", [
    ("weekend_percent", "25", "25"), ("weekend_percent", " 0 ", "0"), ("tax_percent", "100", "100"),
    ("min_booking_paise", "75000", "75000"), ("max_login_attempts", "3", "3"),
    ("late_checkout_time", "13:30", "13:30"), ("late_checkout_time", "9:05", "09:05"),
])
def test_valid_values_are_cleaned(key, text, expected):
    assert setting_rules.check_setting(key, text, CURRENT) == expected


@pytest.mark.parametrize("key, text", [
    ("weekend_percent", "-1"), ("weekend_percent", "101"), ("weekend_percent", "abc"),
    ("weekend_percent", ""), ("weekend_percent", "12.5"), ("tax_percent", "1e3"),
    ("min_booking_paise", "-5"), ("min_booking_paise", "99999999999"),
    ("max_login_attempts", "0"), ("max_login_attempts", "21"),
    ("loyalty_spend_per_point_paise", "0"), ("long_stay_nights", "0"),
    ("late_checkout_time", "25:00"), ("late_checkout_time", "noon"), ("late_checkout_time", ""),
])
def test_bad_values_are_refused(key, text):
    with pytest.raises(ValidationError):
        setting_rules.check_setting(key, text, CURRENT)


def test_unknown_setting_key_is_refused():
    with pytest.raises(ValidationError):
        setting_rules.check_setting("secret_mode", "1", CURRENT)


def test_half_refund_days_cannot_pass_full_refund_days():
    with pytest.raises(ValidationError, match="Half-refund days"):
        setting_rules.check_setting("refund_half_days", "8", CURRENT)
    with pytest.raises(ValidationError, match="Half-refund days"):
        setting_rules.check_setting("refund_full_days", "1", CURRENT)
    assert setting_rules.check_setting("refund_half_days", "7", CURRENT) == "7"


def test_min_nights_cannot_pass_max_nights():
    with pytest.raises(ValidationError, match="Minimum nights"):
        setting_rules.check_setting("min_nights", "31", CURRENT)
    with pytest.raises(ValidationError, match="Minimum nights"):
        setting_rules.check_setting("max_nights", "1", {**CURRENT, "min_nights": "5"})
    assert setting_rules.check_setting("max_nights", "10", CURRENT) == "10"


@pytest.mark.parametrize("text, expected", [("12-15", "12-15"), (" 02-29 ", "02-29"), ("1-5", "01-05")])
def test_season_day_accepts_real_days(text, expected):
    assert setting_rules.check_season_day(text) == expected


@pytest.mark.parametrize("text", ["02-30", "13-01", "00-10", "12/15", "", "abc", "2026-12-15", "04-31"])
def test_season_day_refuses_other_text(text):
    with pytest.raises(ValidationError, match="MM-DD"):
        setting_rules.check_season_day(text)


@pytest.mark.parametrize("value", [-90, 0, 100])
def test_season_percent_in_range(value):
    assert setting_rules.check_season_percent(value) == value


@pytest.mark.parametrize("value", [-91, 101, "x", None, True, 2.5])
def test_season_percent_out_of_range(value):
    with pytest.raises(ValidationError):
        setting_rules.check_season_percent(value)


def test_seasons_overlap_across_new_year():
    assert setting_rules.seasons_overlap(("12-15", "01-15"), ("01-10", "02-10"))
    assert setting_rules.seasons_overlap(("12-15", "01-15"), ("12-20", "12-25"))
    assert not setting_rules.seasons_overlap(("12-15", "01-15"), ("06-01", "08-31"))
    assert setting_rules.seasons_overlap(("06-01", "06-01"), ("05-01", "06-01"))
    assert not setting_rules.seasons_overlap(("06-01", "06-01"), ("06-02", "06-30"))


def test_price_limit():
    setting_rules.check_price_paise(1)
    setting_rules.check_price_paise(setting_rules.MAX_PRICE_PAISE)
    for bad in (0, -5, setting_rules.MAX_PRICE_PAISE + 1, "100", None, True, 1.5):
        with pytest.raises(ValidationError):
            setting_rules.check_price_paise(bad)
