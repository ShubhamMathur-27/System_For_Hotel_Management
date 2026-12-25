from datetime import date

from app.models.pricing import PricingSettings, Season
from app.rules import pricing_rules
from app.rules.pricing_rules import calculate_price
from app.utils.dates import list_nights
from app.utils.money import rupees_to_paise

PEAK = Season("Peak Season", "12-15", "01-15", 30)
OFF = Season("Off Season", "06-01", "08-31", -10)
SETTINGS = PricingSettings(weekend_percent=20, seasons=[PEAK, OFF], long_stay_nights=5, long_stay_percent=10)
BASE = rupees_to_paise(3000)


def price(check_in, check_out, base=BASE, settings=SETTINGS):
    return calculate_price(base, list_nights(check_in, check_out), settings)


def rupees(paise):
    return paise // 100


# 2026-03-02 is a Monday, 2026-03-05 Thursday, 2026-03-06 Friday, 2026-03-07 Saturday.

def test_ac03_thu_fri_sat_nights():
    result = price(date(2026, 3, 5), date(2026, 3, 8))
    assert [rupees(n.price_paise) for n in result.nights] == [3000, 3600, 3600]
    assert rupees(result.room_charge_paise) == 10200
    assert result.long_stay_discount_paise == 0


def test_ac04_five_nights_with_one_weekend_night():
    result = price(date(2026, 3, 2), date(2026, 3, 7))
    assert rupees(result.subtotal_paise) == 15600
    assert rupees(result.long_stay_discount_paise) == 1560
    assert rupees(result.room_charge_paise) == 14040


def test_four_nights_no_discount_five_nights_discount():
    assert price(date(2026, 3, 2), date(2026, 3, 6)).long_stay_discount_paise == 0
    assert price(date(2026, 3, 2), date(2026, 3, 7)).long_stay_discount_paise > 0


def test_peak_season_night():
    assert rupees(price(date(2026, 12, 21), date(2026, 12, 22)).room_charge_paise) == 3900   # Monday


def test_off_season_night():
    assert rupees(price(date(2026, 6, 15), date(2026, 6, 16)).room_charge_paise) == 2700     # Monday


def test_peak_plus_weekend_are_added_then_applied_once():
    # Friday 2026-12-25: +20 weekend +30 peak = +50% -> 4500
    assert rupees(price(date(2026, 12, 25), date(2026, 12, 26)).room_charge_paise) == 4500


def test_season_boundary_dates():
    night = pricing_rules.night_percent
    plain = lambda d: night(d, PricingSettings(0, [PEAK, OFF], 5, 10))
    assert plain(date(2026, 12, 14)) == 0
    assert plain(date(2026, 12, 15)) == 30
    assert plain(date(2027, 1, 15)) == 30
    assert plain(date(2027, 1, 16)) == 0
    assert plain(date(2026, 5, 31)) == 0
    assert plain(date(2026, 6, 1)) == -10
    assert plain(date(2026, 8, 31)) == -10
    assert plain(date(2026, 9, 1)) == 0


def test_stay_crossing_new_year():
    result = price(date(2026, 12, 30), date(2027, 1, 2))      # Wed, Thu, Fri
    assert [rupees(n.price_paise) for n in result.nights] == [3900, 3900, 4500]


def test_percent_rounds_half_up_in_paise():
    result = price(date(2026, 3, 2), date(2026, 3, 3), base=1005, settings=PricingSettings(0, [], 5, 10))
    assert result.room_charge_paise == 1005
    result = price(date(2026, 3, 6), date(2026, 3, 7), base=1005, settings=PricingSettings(15, [], 5, 10))
    assert result.room_charge_paise == 1156          # 1005 + 150.75 -> +151


def test_nothing_hard_coded_weekend_percent_from_settings():
    result = price(date(2026, 3, 6), date(2026, 3, 7), settings=PricingSettings(50, [], 5, 10))
    assert rupees(result.room_charge_paise) == 4500


def test_inactive_season_list_empty_means_no_season():
    result = price(date(2026, 12, 21), date(2026, 12, 22), settings=PricingSettings(20, [], 5, 10))
    assert rupees(result.room_charge_paise) == 3000
