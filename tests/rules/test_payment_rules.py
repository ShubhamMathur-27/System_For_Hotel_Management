import pytest

from app.errors import ValidationError
from app.rules import payment_rules as rules

MIN = 50000   # Rs. 500


def test_ac05_below_minimum_refused():
    with pytest.raises(ValidationError):
        rules.check_advance(40000, room_charge_paise=300000, min_booking_paise=MIN)


@pytest.mark.parametrize("advance", [50000, 100000, 300000])
def test_advance_in_range_ok(advance):
    rules.check_advance(advance, room_charge_paise=300000, min_booking_paise=MIN)


@pytest.mark.parametrize("advance", [0, -1, 300001])
def test_zero_negative_and_too_high_refused(advance):
    with pytest.raises(ValidationError):
        rules.check_advance(advance, room_charge_paise=300000, min_booking_paise=MIN)


def test_charge_below_500_must_be_paid_in_full():
    assert rules.minimum_advance(30000, MIN) == 30000
    rules.check_advance(30000, room_charge_paise=30000, min_booking_paise=MIN)
    with pytest.raises(ValidationError):
        rules.check_advance(20000, room_charge_paise=30000, min_booking_paise=MIN)


def test_charge_of_exactly_500():
    assert rules.minimum_advance(50000, MIN) == 50000


def test_minimum_is_500_for_bigger_charges():
    assert rules.minimum_advance(300000, MIN) == MIN


def test_guest_methods_exclude_cash():
    assert rules.allowed_methods("GUEST") == ("UPI", "CARD")
    with pytest.raises(ValidationError):
        rules.check_method("GUEST", "CASH")


def test_staff_methods_include_cash():
    for role in ("RECEPTIONIST", "ADMIN"):
        assert set(rules.allowed_methods(role)) == {"CASH", "CARD", "UPI"}
        rules.check_method(role, "CASH")


def test_unknown_method_refused():
    with pytest.raises(ValidationError):
        rules.check_method("ADMIN", "BITCOIN")
