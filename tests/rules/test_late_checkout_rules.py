from datetime import time

import pytest

from app.models.bill import LateCheckoutSettings
from app.rules.late_checkout_rules import late_charge

SETTINGS = LateCheckoutSettings(limit=time(12, 0), percent=25)
BASE = 300000


@pytest.mark.parametrize("clock_time", [time(0, 0), time(9, 30), time(11, 59), time(12, 0, 0)])
def test_ac09_up_to_12_00_exactly_is_not_late(clock_time):
    assert late_charge(BASE, clock_time, SETTINGS) == 0


@pytest.mark.parametrize("clock_time", [time(12, 0, 1), time(12, 1), time(18, 0), time(23, 59, 59)])
def test_ac09_after_12_00_charges_25_percent_of_one_night(clock_time):
    assert late_charge(BASE, clock_time, SETTINGS) == 75000          # Rs. 750


def test_limit_and_percent_come_from_settings():
    assert late_charge(BASE, time(14, 0), LateCheckoutSettings(time(15, 0), 25)) == 0
    assert late_charge(BASE, time(16, 0), LateCheckoutSettings(time(15, 0), 50)) == 150000


def test_charge_is_rounded_half_up_in_paise():
    assert late_charge(1002, time(13, 0), SETTINGS) == 251           # 250.5 -> 251
