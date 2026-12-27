from datetime import date

import pytest

from app.errors import BusinessRuleError, NotFoundError, PermissionDenied, ValidationError
from app.models.bill import CheckoutRequest
from app.services import (billing_service, booking_service, payment_service, pricing_service,
                          settings_admin_service as svc, settings_service, stay_service)
from tests.services.helpers import go_to, make_booking

THU, FRI = date(2026, 4, 2), date(2026, 4, 3)       # a Thursday night and a Friday night


def night_charge(db, user, day):
    return pricing_service.get_quote(db, user, 1, day, date.fromordinal(day.toordinal() + 1)) \
        .price.room_charge_paise


def test_list_shows_every_setting_with_a_label(booking_db, admin_user):
    lines = {line.key: line for line in svc.list_settings(booking_db, admin_user)}
    assert lines["weekend_percent"].value == "20" and lines["weekend_percent"].label
    assert len(lines) == 15


def test_weekend_percent_is_used_by_the_next_quote(booking_db, admin_user, guest_user):
    assert night_charge(booking_db, guest_user, FRI) == 360000          # 3000 + 20 percent
    svc.change_setting(booking_db, admin_user, "weekend_percent", "25")
    assert night_charge(booking_db, guest_user, FRI) == 375000
    assert night_charge(booking_db, guest_user, THU) == 300000


def test_tax_percent_is_used_by_the_next_bill(booking_db, admin_user, guest_user, fake_clock):
    booking = make_booking(booking_db, admin_user, guest_user.guest_id)
    go_to(fake_clock, 5)
    stay_service.check_in(booking_db, admin_user, booking.id)
    go_to(fake_clock, 8, 11, 0)
    request = CheckoutRequest(booking.id, balance_method="CASH")
    assert billing_service.preview_bill(booking_db, admin_user, request).tax_paise == 122400
    svc.change_setting(booking_db, admin_user, "tax_percent", "10")
    assert billing_service.preview_bill(booking_db, admin_user, request).tax_paise == 102000


def test_refund_percent_is_used_when_cancelling(booking_db, admin_user, guest_user):
    booking = make_booking(booking_db, admin_user, guest_user.guest_id,
                           date(2026, 3, 4), date(2026, 3, 6))            # 3 days away: part refund
    assert booking_service.preview_refund(booking_db, admin_user, booking.id) == booking.advance_paise // 2
    svc.change_setting(booking_db, admin_user, "refund_half_percent", "80")
    assert booking_service.preview_refund(booking_db, admin_user, booking.id) == booking.advance_paise * 8 // 10


def test_minimum_booking_amount_is_used_for_new_bookings(booking_db, admin_user, guest_user):
    svc.change_setting(booking_db, admin_user, "min_booking_paise", "100000")        # Rs. 1000
    with pytest.raises(ValidationError, match="at least Rs. 1,000.00"):
        make_booking(booking_db, admin_user, guest_user.guest_id, advance=50000)
    make_booking(booking_db, admin_user, guest_user.guest_id, advance=100000)


def test_old_booking_keeps_its_price_when_a_setting_changes(booking_db, admin_user, guest_user):
    booking = make_booking(booking_db, admin_user, guest_user.guest_id,
                           date(2026, 4, 3), date(2026, 4, 4))
    svc.change_setting(booking_db, admin_user, "weekend_percent", "50")
    assert booking_service.get_booking(booking_db, admin_user, booking.id).room_charge_paise == 360000


@pytest.mark.parametrize("key, value", [
    ("weekend_percent", "-1"), ("weekend_percent", "101"), ("weekend_percent", "ten"),
    ("weekend_percent", ""), ("tax_percent", "99999999999999999999"), ("min_booking_paise", "-1"),
    ("late_checkout_time", "99:99"), ("max_login_attempts", "0"), ("refund_half_days", "99")])
def test_bad_values_are_refused_and_nothing_changes(booking_db, admin_user, key, value):
    before = settings_service.get_all(booking_db)
    with pytest.raises(ValidationError):
        svc.change_setting(booking_db, admin_user, key, value)
    assert settings_service.get_all(booking_db) == before


def test_unknown_key_is_refused(booking_db, admin_user):
    with pytest.raises(ValidationError):
        svc.change_setting(booking_db, admin_user, "password_hash", "x")


def test_change_is_audited_with_old_and_new_value(booking_db, admin_user):
    svc.change_setting(booking_db, admin_user, "tax_percent", " 18 ")
    details = booking_db.execute("SELECT details FROM audit_log WHERE action = 'SETTING_CHANGED'").fetchone()[0]
    assert details == "tax_percent: 12 -> 18"
    assert settings_service.get_int(booking_db, "tax_percent") == 18


def test_late_checkout_time_is_saved_with_a_leading_zero(booking_db, admin_user):
    assert svc.change_setting(booking_db, admin_user, "late_checkout_time", "9:30") == "09:30"


# ---------- seasons ----------

def test_new_season_changes_the_price_of_its_nights(booking_db, admin_user, guest_user):
    svc.add_season(booking_db, admin_user, "Festival", "04-01", "04-05", 50)
    assert night_charge(booking_db, guest_user, THU) == 450000          # 3000 + 50 percent


def test_season_percent_can_be_negative_and_season_can_cross_new_year(booking_db, admin_user):
    svc.add_season(booking_db, admin_user, "Winter Deal", "11-20", "02-10", -20)
    assert [s.percent for s in svc.list_seasons(booking_db, admin_user) if s.name == "Winter Deal"] == [-20]


def test_overlapping_season_gives_a_warning_but_is_saved(booking_db, admin_user):
    assert svc.add_season(booking_db, admin_user, "Summer Sale", "06-15", "07-15", -5) == ["Off Season"]
    assert svc.add_season(booking_db, admin_user, "Spring", "03-01", "03-10", 5) == []


@pytest.mark.parametrize("name, start, end, percent", [
    ("", "04-01", "04-05", 10), ("Fest", "02-30", "04-05", 10), ("Fest", "04-01", "13-01", 10),
    ("Fest", "April", "04-05", 10), ("Fest", "04-01", "04-05", 101), ("Fest", "04-01", "04-05", -91),
    ("Fest", "04-01", "04-05", "ten"), ("peak season", "04-01", "04-05", 10)])
def test_bad_season_is_refused(booking_db, admin_user, name, start, end, percent):
    before = len(svc.list_seasons(booking_db, admin_user))
    with pytest.raises((ValidationError, BusinessRuleError)):
        svc.add_season(booking_db, admin_user, name, start, end, percent)
    assert len(svc.list_seasons(booking_db, admin_user)) == before


def test_update_and_switch_off_season(booking_db, admin_user, guest_user):
    season_id = svc.list_seasons(booking_db, admin_user)[0].id
    svc.update_season(booking_db, admin_user, season_id, "Peak Season", "12-20", "01-05", 40)
    assert svc.list_seasons(booking_db, admin_user)[0].percent == 40
    svc.set_season_active(booking_db, admin_user, season_id, False)
    assert svc.list_seasons(booking_db, admin_user)[0].is_active is False
    assert night_charge(booking_db, guest_user, date(2026, 12, 21)) == 300000        # a Monday, no season
    svc.set_season_active(booking_db, admin_user, season_id, True)
    assert night_charge(booking_db, guest_user, date(2026, 12, 21)) == 420000


def test_unknown_season_is_refused(booking_db, admin_user):
    with pytest.raises(NotFoundError):
        svc.update_season(booking_db, admin_user, 999, "Fest", "04-01", "04-05", 10)
    with pytest.raises(NotFoundError):
        svc.set_season_active(booking_db, admin_user, 999, False)


def test_only_admin_may_change_settings(booking_db, receptionist_user, guest_user):
    for who in (receptionist_user, guest_user, None):
        for call in (lambda: svc.list_settings(booking_db, who),
                     lambda: svc.change_setting(booking_db, who, "tax_percent", "5"),
                     lambda: svc.list_seasons(booking_db, who),
                     lambda: svc.add_season(booking_db, who, "Fest", "04-01", "04-05", 10),
                     lambda: svc.update_season(booking_db, who, 1, "Fest", "04-01", "04-05", 10),
                     lambda: svc.set_season_active(booking_db, who, 1, False)):
            with pytest.raises(PermissionDenied):
                call()
    assert settings_service.get_int(booking_db, "tax_percent") == 12
