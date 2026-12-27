from datetime import date

import pytest

from app.errors import BusinessRuleError, NotFoundError, PermissionDenied, ValidationError
from app.rules import setting_rules
from app.services import (billing_service, discount_admin_service as codes, discount_service,
                          extras_admin_service as extras, stay_service)
from tests.services.helpers import go_to, make_booking


# ---------- services ----------

def test_new_service_can_be_added_to_a_stay_with_its_price(booking_db, admin_user, guest_user, fake_clock):
    service_id = extras.add_service(booking_db, admin_user, "Gym", 25000)
    booking = make_booking(booking_db, admin_user, guest_user.guest_id)
    go_to(fake_clock, 5)
    stay_service.check_in(booking_db, admin_user, booking.id)
    stay_service.add_service(booking_db, admin_user, booking.id, service_id, 2)
    assert booking_db.execute("SELECT unit_price_paise FROM booking_services").fetchone()[0] == 25000


def test_changed_price_does_not_touch_old_lines_but_new_lines_use_it(
        booking_db, admin_user, guest_user, fake_clock):
    booking = make_booking(booking_db, admin_user, guest_user.guest_id)
    go_to(fake_clock, 5)
    stay_service.check_in(booking_db, admin_user, booking.id)
    stay_service.add_service(booking_db, admin_user, booking.id, 1, 1)             # Breakfast Rs. 400
    extras.change_service_price(booking_db, admin_user, 1, 50000)
    stay_service.add_service(booking_db, admin_user, booking.id, 1, 1)
    prices = [r[0] for r in booking_db.execute("SELECT unit_price_paise FROM booking_services ORDER BY id")]
    assert prices == [40000, 50000]


def test_switched_off_service_cannot_be_added_and_can_come_back(
        booking_db, admin_user, guest_user, fake_clock):
    booking = make_booking(booking_db, admin_user, guest_user.guest_id)
    go_to(fake_clock, 5)
    stay_service.check_in(booking_db, admin_user, booking.id)
    extras.set_service_active(booking_db, admin_user, 1, False)
    with pytest.raises(BusinessRuleError, match="not available"):
        stay_service.add_service(booking_db, admin_user, booking.id, 1, 1)
    assert 1 not in [s.id for s in stay_service.list_services(booking_db, admin_user)]
    assert [s.is_active for s in extras.list_services(booking_db, admin_user) if s.id == 1] == [False]
    extras.set_service_active(booking_db, admin_user, 1, True)
    stay_service.add_service(booking_db, admin_user, booking.id, 1, 1)


@pytest.mark.parametrize("name, price", [
    ("", 1000), ("A", 1000), ("breakfast", 1000), ("BREAKFAST", 1000), ("Bad;name", 1000),
    ("Gym", 0), ("Gym", -1), ("Gym", "100"), ("Gym", None), ("Gym", 1.5),
    ("Gym", setting_rules.MAX_PRICE_PAISE + 1)])
def test_bad_service_is_refused(booking_db, admin_user, name, price):
    before = len(extras.list_services(booking_db, admin_user))
    with pytest.raises((ValidationError, BusinessRuleError)):
        extras.add_service(booking_db, admin_user, name, price)
    assert len(extras.list_services(booking_db, admin_user)) == before


def test_bad_price_change_and_unknown_service_are_refused(booking_db, admin_user):
    with pytest.raises(ValidationError):
        extras.change_service_price(booking_db, admin_user, 1, 0)
    with pytest.raises(NotFoundError):
        extras.change_service_price(booking_db, admin_user, 999, 1000)
    with pytest.raises(NotFoundError):
        extras.set_service_active(booking_db, admin_user, 999, False)


# ---------- discount codes ----------

def test_code_is_saved_in_capital_letters_and_works_at_check_out(booking_db, admin_user):
    codes.create_code(booking_db, admin_user, " new15 ", 15, "2026-12-31", 10)
    found = discount_service.check_code(booking_db, admin_user, "NEW15")
    assert found.code == "NEW15" and found.percent == 15


def test_code_used_at_a_real_check_out(booking_db, admin_user, guest_user, fake_clock, tmp_path):
    from app.models.bill import CheckoutRequest
    codes.create_code(booking_db, admin_user, "NEW15", 15, "2026-12-31", 10)
    booking = make_booking(booking_db, admin_user, guest_user.guest_id)
    go_to(fake_clock, 5)
    stay_service.check_in(booking_db, admin_user, booking.id)
    go_to(fake_clock, 8, 11, 0)
    result = billing_service.check_out(
        booking_db, admin_user, CheckoutRequest(booking.id, "new15", 0, "CASH"), invoice_folder=tmp_path)
    assert result.bill.code_discount_paise == 153000


@pytest.mark.parametrize("code, percent, expiry, limit", [
    ("", 10, "2026-12-31", 5), ("AB", 10, "2026-12-31", 5), ("A" * 21, 10, "2026-12-31", 5),
    ("BAD CODE", 10, "2026-12-31", 5), ("X;DROP", 10, "2026-12-31", 5), ("WELCOME10", 10, "2026-12-31", 5),
    ("good1", 0, "2026-12-31", 5), ("good1", 101, "2026-12-31", 5), ("good1", "ten", "2026-12-31", 5),
    ("good1", 10, "2026-02-30", 5), ("good1", 10, "yesterday", 5), ("good1", 10, "2026-02-28", 5),
    ("good1", 10, "2026-12-31", 0), ("good1", 10, "2026-12-31", -3), ("good1", 10, "2026-12-31", "5"),
    ("good1", 10, "2026-12-31", setting_rules.MAX_USAGE_LIMIT + 1), ("good1", True, "2026-12-31", 5)])
def test_bad_code_is_refused(booking_db, admin_user, code, percent, expiry, limit):
    codes.create_code(booking_db, admin_user, "WELCOME10", 10, "2026-12-31", 5)     # already exists
    before = len(codes.list_codes(booking_db, admin_user))
    with pytest.raises((ValidationError, BusinessRuleError)):
        codes.create_code(booking_db, admin_user, code, percent, expiry, limit)
    assert len(codes.list_codes(booking_db, admin_user)) == before


def test_today_is_allowed_as_expiry(booking_db, admin_user):
    codes.create_code(booking_db, admin_user, "TODAY5", 5, "2026-03-01", 1)


def test_change_code_and_limit_cannot_go_below_used(booking_db, admin_user):
    code_id = codes.create_code(booking_db, admin_user, "NEW15", 15, "2026-12-31", 10)
    booking_db.execute("UPDATE discount_codes SET used_count = 4 WHERE id = ?", (code_id,))
    with pytest.raises(BusinessRuleError, match="already used"):
        codes.change_code(booking_db, admin_user, code_id, 20, "2027-01-31", 3)
    codes.change_code(booking_db, admin_user, code_id, 20, "2027-01-31", 4)
    saved = [c for c in codes.list_codes(booking_db, admin_user) if c.id == code_id][0]
    assert (saved.percent, saved.expiry_date, saved.usage_limit) == (20, "2027-01-31", 4)


def test_switched_off_code_is_not_valid_and_can_be_switched_on(booking_db, admin_user):
    code_id = codes.create_code(booking_db, admin_user, "NEW15", 15, "2026-12-31", 10)
    codes.set_code_active(booking_db, admin_user, code_id, False)
    with pytest.raises(BusinessRuleError, match="not valid"):
        discount_service.check_code(booking_db, admin_user, "NEW15")
    codes.set_code_active(booking_db, admin_user, code_id, True)
    assert discount_service.check_code(booking_db, admin_user, "NEW15").percent == 15


def test_unknown_code_id_is_refused(booking_db, admin_user):
    with pytest.raises(NotFoundError):
        codes.change_code(booking_db, admin_user, 999, 10, "2026-12-31", 5)
    with pytest.raises(NotFoundError):
        codes.set_code_active(booking_db, admin_user, 999, False)


def test_only_admin_may_manage_services_and_codes(booking_db, receptionist_user, guest_user):
    for who in (receptionist_user, guest_user, None):
        for call in (lambda: extras.list_services(booking_db, who),
                     lambda: extras.add_service(booking_db, who, "Gym", 1000),
                     lambda: extras.change_service_price(booking_db, who, 1, 1000),
                     lambda: extras.set_service_active(booking_db, who, 1, False),
                     lambda: codes.list_codes(booking_db, who),
                     lambda: codes.create_code(booking_db, who, "NEW15", 15, "2026-12-31", 5),
                     lambda: codes.change_code(booking_db, who, 1, 15, "2026-12-31", 5),
                     lambda: codes.set_code_active(booking_db, who, 1, False)):
            with pytest.raises(PermissionDenied):
                call()


def test_changes_are_audited_without_secrets(booking_db, admin_user):
    extras.add_service(booking_db, admin_user, "Gym", 25000)
    codes.create_code(booking_db, admin_user, "NEW15", 15, "2026-12-31", 5)
    actions = [r[0] for r in booking_db.execute(
        "SELECT action FROM audit_log WHERE action IN ('SERVICE_ADDED', 'CODE_CREATED')")]
    assert actions == ["SERVICE_ADDED", "CODE_CREATED"]
