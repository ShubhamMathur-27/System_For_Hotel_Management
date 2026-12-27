import pytest

from app.models.pricing import RefundSettings
from app.rules.refund_rules import calculate_refund

SETTINGS = RefundSettings(full_days=7, half_days=2, half_percent=50)


@pytest.mark.parametrize("days,expected", [(30, 100000), (8, 100000), (7, 50000), (3, 50000),
                                           (2, 50000), (1, 0), (0, 0)])
def test_ac07_refund_by_days_before_check_in(days, expected):
    assert calculate_refund(100000, days, SETTINGS) == expected


def test_odd_paise_rounds_half_up():
    assert calculate_refund(1001, 5, SETTINGS) == 501


def test_limits_come_from_settings():
    assert calculate_refund(100000, 5, RefundSettings(3, 1, 25)) == 100000
    assert calculate_refund(100000, 2, RefundSettings(3, 1, 25)) == 25000


def test_refund_never_more_than_advance():
    assert calculate_refund(100000, 100, SETTINGS) == 100000
