from datetime import date

import pytest

from app.errors import BusinessRuleError, NotFoundError, PermissionDenied, ValidationError
from app.services import stay_service
from tests.services.helpers import go_to, make_booking, room_status, status_of


@pytest.fixture
def booked(booking_db, admin_user, guest_user):
    """Booking BK000001: room 1 (Standard, Rs. 3000), 5 -> 8 March, booked on 1 March."""
    return make_booking(booking_db, admin_user, guest_user.guest_id)


# ---------- check-in (BRL-10) ----------

def test_check_in_on_the_date(booking_db, admin_user, booked, fake_clock):
    go_to(fake_clock, 5)
    result = stay_service.check_in(booking_db, admin_user, booked.id)
    assert result.status == "CHECKED_IN"
    assert room_status(booking_db, 1) == "Occupied"
    assert booking_db.execute("SELECT checked_in_at FROM bookings").fetchone()[0] == "2026-03-05 10:00:00"
    assert booking_db.execute("SELECT COUNT(*) FROM audit_log WHERE action = 'CHECKED_IN'").fetchone()[0] == 1


def test_check_in_on_the_last_night_is_ok(booking_db, admin_user, booked, fake_clock):
    go_to(fake_clock, 7)
    assert stay_service.check_in(booking_db, admin_user, booked.id).status == "CHECKED_IN"


def test_check_in_too_early_refused(booking_db, admin_user, booked):
    with pytest.raises(ValidationError):
        stay_service.check_in(booking_db, admin_user, booked.id)
    assert status_of(booking_db, booked.id) == "BOOKED"


@pytest.mark.parametrize("day", [8, 9])
def test_check_in_on_or_after_check_out_date_refused(booking_db, admin_user, booked, fake_clock, day):
    go_to(fake_clock, day)
    with pytest.raises(ValidationError):
        stay_service.check_in(booking_db, admin_user, booked.id)


def test_check_in_twice_refused(booking_db, admin_user, booked, fake_clock):
    go_to(fake_clock, 5)
    stay_service.check_in(booking_db, admin_user, booked.id)
    with pytest.raises(BusinessRuleError):
        stay_service.check_in(booking_db, admin_user, booked.id)


def test_check_in_cancelled_booking_refused(booking_db, admin_user, guest_user, booked, fake_clock):
    from app.services import booking_service
    booking_service.cancel_booking(booking_db, guest_user, booked.id)
    go_to(fake_clock, 5)
    with pytest.raises(BusinessRuleError):
        stay_service.check_in(booking_db, admin_user, booked.id)


@pytest.mark.parametrize("room_state", ["Occupied", "Needs Cleaning", "Under Maintenance"])
def test_check_in_needs_an_available_room(booking_db, admin_user, booked, fake_clock, room_state):
    booking_db.execute("UPDATE rooms SET status = ? WHERE id = 1", (room_state,))
    go_to(fake_clock, 5)
    with pytest.raises(BusinessRuleError) as error:
        stay_service.check_in(booking_db, admin_user, booked.id)
    assert room_state in error.value.message
    assert status_of(booking_db, booked.id) == "BOOKED"


def test_check_in_permissions_and_unknown_booking(booking_db, guest_user, admin_user, booked):
    with pytest.raises(PermissionDenied):
        stay_service.check_in(booking_db, guest_user, booked.id)
    with pytest.raises(PermissionDenied):
        stay_service.check_in(booking_db, None, booked.id)
    with pytest.raises(NotFoundError):
        stay_service.check_in(booking_db, admin_user, 9999)


# ---------- services (FR-30) ----------

@pytest.fixture
def checked_in(booking_db, admin_user, booked, fake_clock):
    go_to(fake_clock, 5)
    return stay_service.check_in(booking_db, admin_user, booked.id)


def lines(db):
    return db.execute("SELECT service_id, quantity, unit_price_paise FROM booking_services ORDER BY id").fetchall()


def test_add_service_saves_todays_price(booking_db, admin_user, checked_in):
    stay_service.add_service(booking_db, admin_user, checked_in.id, 1, 2)       # Breakfast x2
    assert [tuple(r) for r in lines(booking_db)] == [(1, 2, 40000)]


def test_old_line_keeps_its_price_when_the_service_price_changes(booking_db, admin_user, checked_in):
    stay_service.add_service(booking_db, admin_user, checked_in.id, 1, 1)
    booking_db.execute("UPDATE services SET price_paise = 99900 WHERE id = 1")
    stay_service.add_service(booking_db, admin_user, checked_in.id, 1, 1)
    assert [r["unit_price_paise"] for r in lines(booking_db)] == [40000, 99900]


@pytest.mark.parametrize("quantity", [0, 21, -1, "2", 2.5, True, None])
def test_bad_quantity_refused(booking_db, admin_user, checked_in, quantity):
    with pytest.raises(ValidationError):
        stay_service.add_service(booking_db, admin_user, checked_in.id, 1, quantity)
    assert lines(booking_db) == []


def test_quantity_limits_are_allowed(booking_db, admin_user, checked_in):
    stay_service.add_service(booking_db, admin_user, checked_in.id, 1, 1)
    stay_service.add_service(booking_db, admin_user, checked_in.id, 1, 20)
    assert len(lines(booking_db)) == 2


def test_inactive_and_unknown_service_refused(booking_db, admin_user, checked_in):
    booking_db.execute("UPDATE services SET is_active = 0 WHERE id = 1")
    with pytest.raises(BusinessRuleError):
        stay_service.add_service(booking_db, admin_user, checked_in.id, 1, 1)
    with pytest.raises(NotFoundError):
        stay_service.add_service(booking_db, admin_user, checked_in.id, 999, 1)


def test_service_only_while_checked_in(booking_db, admin_user, booked):
    with pytest.raises(BusinessRuleError):
        stay_service.add_service(booking_db, admin_user, booked.id, 1, 1)


def test_service_permissions(booking_db, guest_user, checked_in):
    with pytest.raises(PermissionDenied):
        stay_service.add_service(booking_db, guest_user, checked_in.id, 1, 1)


def test_list_services_only_active(booking_db, admin_user):
    booking_db.execute("UPDATE services SET is_active = 0 WHERE id = 1")
    names = [s.name for s in stay_service.list_services(booking_db, admin_user)]
    assert len(names) == 5 and "Breakfast" not in names


# ---------- extend stay (FR-27) ----------

def test_extend_booked_stay_reprices(booking_db, admin_user, booked):
    result = stay_service.extend_stay(booking_db, admin_user, booked.id, date(2026, 3, 10))
    assert result.check_out_date == "2026-03-10" and result.nights == 5
    assert result.room_charge_paise == 1458000       # Thu..Mon = 16,200 minus 10% long stay
    assert result.advance_paise == 50000


def test_extend_checked_in_stay(booking_db, admin_user, checked_in):
    assert stay_service.extend_stay(booking_db, admin_user, checked_in.id, date(2026, 3, 9)).nights == 4


@pytest.mark.parametrize("new_out", [date(2026, 3, 8), date(2026, 3, 7)])
def test_new_check_out_must_be_later(booking_db, admin_user, booked, new_out):
    with pytest.raises(ValidationError):
        stay_service.extend_stay(booking_db, admin_user, booked.id, new_out)


def test_extend_over_30_nights_refused(booking_db, admin_user, booked):
    with pytest.raises(ValidationError):
        stay_service.extend_stay(booking_db, admin_user, booked.id, date(2026, 4, 5))


def test_extend_into_another_booking_refused_but_touching_is_fine(booking_db, admin_user, other_guest_user, booked):
    make_booking(booking_db, admin_user, other_guest_user.guest_id, date(2026, 3, 10), date(2026, 3, 12))
    with pytest.raises(BusinessRuleError):
        stay_service.extend_stay(booking_db, admin_user, booked.id, date(2026, 3, 11))
    assert stay_service.extend_stay(booking_db, admin_user, booked.id, date(2026, 3, 10)).nights == 5


@pytest.mark.parametrize("status", ["CANCELLED", "CHECKED_OUT"])
def test_extend_wrong_status_refused(booking_db, admin_user, booked, status):
    booking_db.execute("UPDATE bookings SET status = ? WHERE id = ?", (status, booked.id))
    with pytest.raises(BusinessRuleError):
        stay_service.extend_stay(booking_db, admin_user, booked.id, date(2026, 3, 9))


def test_extend_permissions(booking_db, guest_user, booked):
    with pytest.raises(PermissionDenied):
        stay_service.extend_stay(booking_db, guest_user, booked.id, date(2026, 3, 9))


# ---------- due today ----------

def test_due_today_lists_arrivals_and_departures_of_the_hotel(booking_db, admin_user, guest_user,
                                                              other_guest_user, fake_clock):
    arriving = make_booking(booking_db, admin_user, guest_user.guest_id, date(2026, 3, 5), date(2026, 3, 7))
    leaving = make_booking(booking_db, admin_user, other_guest_user.guest_id, date(2026, 3, 2), date(2026, 3, 5), room=2)
    make_booking(booking_db, admin_user, guest_user.guest_id, date(2026, 3, 5), date(2026, 3, 7), room=9)   # hotel 2
    go_to(fake_clock, 2)
    stay_service.check_in(booking_db, admin_user, leaving.id)
    go_to(fake_clock, 5)
    due = stay_service.list_due_today(booking_db, admin_user, 1)
    assert [b.id for b in due.arrivals] == [arriving.id]
    assert [b.id for b in due.departures] == [leaving.id]


def test_due_today_errors(booking_db, admin_user, guest_user):
    with pytest.raises(NotFoundError):
        stay_service.list_due_today(booking_db, admin_user, 999)
    with pytest.raises(PermissionDenied):
        stay_service.list_due_today(booking_db, guest_user, 1)
