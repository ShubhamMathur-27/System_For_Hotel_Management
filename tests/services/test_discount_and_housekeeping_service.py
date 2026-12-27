from datetime import date

import pytest

from app.errors import BusinessRuleError, NotFoundError, PermissionDenied
from app.repositories import discount_repository
from app.services import discount_service, housekeeping_service
from tests.services.helpers import room_status


@pytest.fixture
def codes(booking_db):
    for code, percent, expiry, limit in (("WELCOME10", 10, "2026-12-31", 100), ("OLD5", 5, "2026-02-28", 10),
                                         ("TODAY5", 5, "2026-03-01", 10), ("USED", 5, "2026-12-31", 1)):
        discount_repository.add_code(booking_db, code, percent, expiry, limit)
    booking_db.execute("UPDATE discount_codes SET used_count = 1 WHERE code = 'USED'")
    return booking_db


# ---------- discount codes ----------

def test_valid_code_any_letter_case(codes, admin_user):
    for text in ("WELCOME10", "welcome10", "  Welcome10 "):
        assert discount_service.check_code(codes, admin_user, text).percent == 10


def test_code_that_expires_today_is_ok(codes, admin_user):
    assert discount_service.check_code(codes, admin_user, "TODAY5").code == "TODAY5"


@pytest.mark.parametrize("text", ["", "   ", "NOPE", "WELCOME 10", "' OR 1=1 --", "A" * 21])
def test_unknown_or_odd_codes_are_invalid(codes, admin_user, text):
    with pytest.raises(BusinessRuleError):
        discount_service.check_code(codes, admin_user, text)


def test_expired_code(codes, admin_user):
    with pytest.raises(BusinessRuleError) as error:
        discount_service.check_code(codes, admin_user, "OLD5")
    assert "expired" in error.value.message


def test_limit_reached(codes, admin_user):
    with pytest.raises(BusinessRuleError) as error:
        discount_service.check_code(codes, admin_user, "USED")
    assert "limit" in error.value.message


def test_inactive_code(codes, admin_user):
    codes.execute("UPDATE discount_codes SET is_active = 0 WHERE code = 'WELCOME10'")
    with pytest.raises(BusinessRuleError):
        discount_service.check_code(codes, admin_user, "WELCOME10")


def test_code_check_is_staff_only(codes, guest_user):
    with pytest.raises(PermissionDenied):
        discount_service.check_code(codes, guest_user, "WELCOME10")


# ---------- housekeeping (BRL-16) ----------

def test_dirty_rooms_listed_and_cleaned(booking_db, admin_user):
    booking_db.execute("UPDATE rooms SET status = 'Needs Cleaning' WHERE id IN (1, 9)")
    rooms = housekeeping_service.list_rooms_to_clean(booking_db, admin_user, 1)
    assert [r.id for r in rooms] == [1]                    # room 9 is in hotel 2
    housekeeping_service.mark_cleaned(booking_db, admin_user, 1)
    assert room_status(booking_db, 1) == "Available"
    assert booking_db.execute("SELECT COUNT(*) FROM audit_log WHERE action = 'ROOM_CLEANED'").fetchone()[0] == 1
    assert housekeeping_service.list_rooms_to_clean(booking_db, admin_user, 1) == []


@pytest.mark.parametrize("state", ["Available", "Occupied", "Under Maintenance"])
def test_only_dirty_rooms_can_be_marked_cleaned(booking_db, admin_user, state):
    booking_db.execute("UPDATE rooms SET status = ? WHERE id = 1", (state,))
    with pytest.raises(BusinessRuleError):
        housekeeping_service.mark_cleaned(booking_db, admin_user, 1)
    assert room_status(booking_db, 1) == state


def test_housekeeping_errors_and_permissions(booking_db, admin_user, guest_user):
    with pytest.raises(NotFoundError):
        housekeeping_service.mark_cleaned(booking_db, admin_user, 9999)
    with pytest.raises(NotFoundError):
        housekeeping_service.list_rooms_to_clean(booking_db, admin_user, 999)
    with pytest.raises(PermissionDenied):
        housekeeping_service.list_rooms_to_clean(booking_db, guest_user, 1)
    with pytest.raises(PermissionDenied):
        housekeeping_service.mark_cleaned(booking_db, guest_user, 1)
