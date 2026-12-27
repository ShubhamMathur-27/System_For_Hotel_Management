from datetime import date, datetime

import pytest

from app.errors import BusinessRuleError, NotFoundError, PermissionDenied, ValidationError
from app.models.booking import BookingRequest
from app.services import availability_service, booking_service, payment_service

ROOM = 1                  # hotel 1, Standard, Rs. 3000 per night
HOTEL = 1


def request(guest_id, room=ROOM, check_in=date(2026, 3, 5), check_out=date(2026, 3, 8),
            advance=50000, method="UPI"):
    return BookingRequest(guest_id, room, check_in, check_out, advance, method)


def book(db, user, **changes):
    guest_id = changes.pop("guest_id", user.guest_id)
    return booking_service.create_booking(db, user, request(guest_id, **changes))


def count(db, table="bookings"):
    return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


@pytest.fixture
def guest(booking_db, guest_user):
    return guest_user


@pytest.fixture
def payment_calls(monkeypatch):
    """Records every payment taken."""
    calls = []
    real = payment_service.charge

    def spy(method, amount_paise):
        calls.append((method, amount_paise))
        return real(method, amount_paise)
    monkeypatch.setattr(payment_service, "charge", spy)
    return calls


# ---------- create ----------

def test_create_booking_saves_everything(booking_db, guest):
    booking = book(booking_db, guest)
    assert booking.booking_number == "BK000001"
    assert booking.status == "BOOKED"
    assert booking.nights == 3
    assert booking.room_charge_paise == 1020000          # AC-03: 3000 + 3600 + 3600
    assert booking.advance_paise == 50000
    assert booking.payment_method == "UPI"
    assert booking.payment_reference.startswith("PAY-20260301-")
    assert booking.hotel_name == "Grand Delhi Palace" and booking.room_number == "101"


def test_booking_numbers_are_unique_and_in_order(booking_db, guest):
    first = book(booking_db, guest)
    second = book(booking_db, guest, room=2)
    assert (first.booking_number, second.booking_number) == ("BK000001", "BK000002")
    assert first.payment_reference != second.payment_reference


def test_audit_entry_written(booking_db, guest):
    book(booking_db, guest)
    assert count(booking_db, "audit_log WHERE action = 'BOOKING_CREATED'") == 1


def test_payment_reference_has_no_secret_card_data(booking_db, guest):
    reference = payment_service.charge("CARD", 50000)
    assert reference.startswith("PAY-") and len(reference) == len("PAY-20260301-123456")


# ---------- overlap (AC-01, AC-02) ----------

def test_overlapping_dates_refused(booking_db, guest):
    book(booking_db, guest)
    with pytest.raises(BusinessRuleError):
        book(booking_db, guest, check_in=date(2026, 3, 7), check_out=date(2026, 3, 9))
    assert count(booking_db) == 1


def test_back_to_back_booking_allowed(booking_db, guest):
    book(booking_db, guest)
    book(booking_db, guest, check_in=date(2026, 3, 8), check_out=date(2026, 3, 10))
    assert count(booking_db) == 2


def test_other_room_same_dates_allowed(booking_db, guest):
    book(booking_db, guest)
    book(booking_db, guest, room=2)
    assert count(booking_db) == 2


def test_overlap_refused_before_any_payment(booking_db, guest, payment_calls):
    book(booking_db, guest)
    payment_calls.clear()
    with pytest.raises(BusinessRuleError):
        book(booking_db, guest)
    assert payment_calls == []


def test_room_taken_by_someone_else_after_search_is_refused(booking_db, guest, receptionist_user):
    rooms = availability_service.list_free_rooms(booking_db, guest, HOTEL, date(2026, 3, 5), date(2026, 3, 8))
    assert ROOM in [room.id for room in rooms]
    from app.services import guest_service      # a second user books the room first
    other = guest_service.add_walk_in_guest(booking_db, receptionist_user, "Neha Singh", "9000000001", "n@example.com")
    book(booking_db, receptionist_user, guest_id=other.id, method="CASH")
    with pytest.raises(BusinessRuleError):
        book(booking_db, guest)


def test_cancelled_room_can_be_booked_again(booking_db, guest):
    first = book(booking_db, guest)
    booking_service.cancel_booking(booking_db, guest, first.id)
    book(booking_db, guest)
    assert count(booking_db) == 2


# ---------- rooms and dates ----------

def test_maintenance_room_refused(booking_db, guest):
    booking_db.execute("UPDATE rooms SET status = 'Under Maintenance' WHERE id = ?", (ROOM,))
    with pytest.raises(BusinessRuleError):
        book(booking_db, guest)
    assert count(booking_db) == 0


def test_unknown_room_and_inactive_hotel(booking_db, guest):
    with pytest.raises(NotFoundError):
        book(booking_db, guest, room=9999)
    booking_db.execute("UPDATE hotels SET is_active = 0 WHERE id = ?", (HOTEL,))
    with pytest.raises(NotFoundError):
        book(booking_db, guest)


@pytest.mark.parametrize("check_in,check_out", [
    (date(2026, 2, 28), date(2026, 3, 2)),         # check-in in the past
    (date(2026, 3, 5), date(2026, 3, 5)),          # 0 nights
    (date(2026, 3, 8), date(2026, 3, 5)),          # backwards
    (date(2026, 3, 2), date(2026, 4, 2)),          # 31 nights
])
def test_bad_dates_refused_and_nothing_saved(booking_db, guest, check_in, check_out):
    with pytest.raises(ValidationError):
        book(booking_db, guest, check_in=check_in, check_out=check_out)
    assert count(booking_db) == 0


def test_check_in_today_and_30_nights_allowed(booking_db, guest):
    book(booking_db, guest, check_in=date(2026, 3, 1), check_out=date(2026, 3, 31))


# ---------- booking amount and payment ----------

def test_ac05_advance_below_500_refused_nothing_saved(booking_db, guest, payment_calls):
    with pytest.raises(ValidationError):
        book(booking_db, guest, advance=40000)
    assert count(booking_db) == 0 and payment_calls == []


@pytest.mark.parametrize("advance", [0, -100, 1020001])
def test_advance_zero_negative_or_above_charge_refused(booking_db, guest, advance):
    with pytest.raises(ValidationError):
        book(booking_db, guest, advance=advance)
    assert count(booking_db) == 0


def test_advance_can_equal_room_charge(booking_db, guest):
    assert book(booking_db, guest, advance=1020000).advance_paise == 1020000


def test_ac06_payment_cancelled_saves_nothing(booking_db, guest, monkeypatch):
    from app import messages

    def cancelled(method, amount_paise):
        raise BusinessRuleError(messages.PAYMENT_CANCELLED)
    monkeypatch.setattr(payment_service, "charge", cancelled)
    with pytest.raises(BusinessRuleError):
        book(booking_db, guest)
    assert count(booking_db) == 0 and count(booking_db, "audit_log WHERE action = 'BOOKING_CREATED'") == 0
    monkeypatch.undo()
    book(booking_db, guest)           # the room is still free


def test_payment_failure_saves_nothing(booking_db, guest, monkeypatch):
    from app import messages

    def failed(method, amount_paise):
        raise BusinessRuleError(messages.PAYMENT_FAILED)
    monkeypatch.setattr(payment_service, "charge", failed)
    with pytest.raises(BusinessRuleError):
        book(booking_db, guest)
    assert count(booking_db) == 0


def test_guest_cannot_pay_cash_staff_can(booking_db, guest, receptionist_user):
    with pytest.raises(ValidationError):
        book(booking_db, guest, method="CASH")
    assert count(booking_db) == 0
    book(booking_db, receptionist_user, guest_id=guest.guest_id, method="CASH")
    assert count(booking_db) == 1


def test_unknown_payment_method_refused(booking_db, guest):
    with pytest.raises(ValidationError):
        book(booking_db, guest, method="BITCOIN")


# ---------- who may book ----------

def test_guest_cannot_book_for_other_guest(booking_db, guest, other_guest_user):
    with pytest.raises(PermissionDenied):
        book(booking_db, guest, guest_id=other_guest_user.guest_id)
    assert count(booking_db) == 0


def test_staff_books_for_any_guest(booking_db, admin_user, guest):
    booking = book(booking_db, admin_user, guest_id=guest.guest_id, method="CARD")
    assert booking.guest_id == guest.guest_id
    row = booking_db.execute("SELECT created_by FROM bookings").fetchone()
    assert row["created_by"] == admin_user.id


def test_unknown_guest_and_no_login(booking_db, guest, admin_user):
    with pytest.raises(NotFoundError):
        book(booking_db, admin_user, guest_id=9999, method="CASH")
    with pytest.raises(PermissionDenied):
        booking_service.create_booking(booking_db, None, request(guest.guest_id))


# ---------- my bookings / get / find ----------

def test_guest_sees_only_own_bookings(booking_db, guest, other_guest_user):
    book(booking_db, guest)
    book(booking_db, other_guest_user, room=2)
    mine = booking_service.list_my_bookings(booking_db, guest)
    assert [b.guest_id for b in mine] == [guest.guest_id]


def test_staff_has_no_my_bookings(booking_db, admin_user):
    with pytest.raises(PermissionDenied):
        booking_service.list_my_bookings(booking_db, admin_user)


def test_ac14_guest_cannot_open_other_guests_booking(booking_db, guest, other_guest_user):
    other_booking = book(booking_db, other_guest_user)
    with pytest.raises(PermissionDenied):
        booking_service.get_booking(booking_db, guest, other_booking.id)


def test_get_booking_own_staff_and_unknown(booking_db, guest, admin_user):
    booking = book(booking_db, guest)
    assert booking_service.get_booking(booking_db, guest, booking.id).id == booking.id
    assert booking_service.get_booking(booking_db, admin_user, booking.id).id == booking.id
    with pytest.raises(NotFoundError):
        booking_service.get_booking(booking_db, admin_user, 9999)


def test_find_bookings_by_number_name_phone_and_date(booking_db, guest, admin_user):
    booking = book(booking_db, guest)
    for text in ("BK000001", "bk000001", "ravi", "98765", "2026-03-06", "2026-03-05"):
        assert [b.id for b in booking_service.find_bookings(booking_db, admin_user, text)] == [booking.id], text
    for text in ("BK999999", "zzzz", "2026-03-08", "2026-03-04"):
        assert booking_service.find_bookings(booking_db, admin_user, text) == [], text


@pytest.mark.parametrize("text", ["", "   ", "2026-02-30", "a" * 61])
def test_find_bookings_bad_text_refused(booking_db, admin_user, text):
    with pytest.raises(ValidationError):
        booking_service.find_bookings(booking_db, admin_user, text)


@pytest.mark.parametrize("text", ["%", "_", "' OR 1=1 --"])
def test_find_bookings_special_text_is_harmless(booking_db, guest, admin_user, text):
    book(booking_db, guest)
    assert booking_service.find_bookings(booking_db, admin_user, text) == []


def test_guest_cannot_find_bookings(booking_db, guest):
    with pytest.raises(PermissionDenied):
        booking_service.find_bookings(booking_db, guest, "ravi")


# ---------- cancel and refund (AC-07) ----------

@pytest.mark.parametrize("check_in,refund", [
    (date(2026, 3, 10), 50000),    # 9 days before: full advance back
    (date(2026, 3, 9), 50000),     # 8 days
    (date(2026, 3, 8), 25000),     # 7 days: half
    (date(2026, 3, 3), 25000),     # 2 days: half
    (date(2026, 3, 2), 0),         # 1 day
    (date(2026, 3, 1), 0),         # 0 days (today)
])
def test_refund_by_days_before_check_in(booking_db, guest, check_in, refund):
    booking = book(booking_db, guest, check_in=check_in, check_out=date.fromordinal(check_in.toordinal() + 2))
    assert booking_service.preview_refund(booking_db, guest, booking.id) == refund
    cancelled = booking_service.cancel_booking(booking_db, guest, booking.id)
    assert cancelled.status == "CANCELLED" and cancelled.refund_paise == refund
    assert count(booking_db, "audit_log WHERE action = 'BOOKING_CANCELLED'") == 1


def test_cancel_twice_refused(booking_db, guest):
    booking = book(booking_db, guest)
    booking_service.cancel_booking(booking_db, guest, booking.id)
    with pytest.raises(BusinessRuleError):
        booking_service.cancel_booking(booking_db, guest, booking.id)


@pytest.mark.parametrize("status", ["CHECKED_IN", "CHECKED_OUT"])
def test_cancel_after_check_in_refused(booking_db, guest, status):
    booking = book(booking_db, guest)
    booking_db.execute("UPDATE bookings SET status = ? WHERE id = ?", (status, booking.id))
    with pytest.raises(BusinessRuleError):
        booking_service.cancel_booking(booking_db, guest, booking.id)


def test_cancel_when_check_in_date_is_past_refused(booking_db, guest, fake_clock):
    booking = book(booking_db, guest)
    fake_clock(datetime(2026, 3, 6, 9, 0, 0))
    with pytest.raises(BusinessRuleError):
        booking_service.cancel_booking(booking_db, guest, booking.id)


def test_guest_cannot_cancel_other_guests_booking_staff_can(booking_db, guest, other_guest_user, admin_user):
    other_booking = book(booking_db, other_guest_user)
    with pytest.raises(PermissionDenied):
        booking_service.cancel_booking(booking_db, guest, other_booking.id)
    assert booking_service.cancel_booking(booking_db, admin_user, other_booking.id).status == "CANCELLED"


def test_cancel_unknown_booking(booking_db, guest):
    with pytest.raises(NotFoundError):
        booking_service.cancel_booking(booking_db, guest, 9999)
