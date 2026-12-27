import pytest

from app.errors import BusinessRuleError, NotFoundError, PermissionDenied, ValidationError
from app.services import hotel_admin_service as svc, hotel_service
from tests.services.helpers import make_booking


def test_admin_adds_a_hotel_that_guests_can_see(booking_db, admin_user, guest_user):
    hotel_id = svc.add_hotel(booking_db, admin_user, 1, "  New   Star Hotel ")
    names = [h.name for h in hotel_service.list_hotels(booking_db, guest_user, 1)]
    assert "New Star Hotel" in names
    assert booking_db.execute("SELECT name FROM hotels WHERE id = ?", (hotel_id,)).fetchone()[0] \
        == "New Star Hotel"


@pytest.mark.parametrize("name", ["", "  ", None, "A", "x" * 61, "Bad; DROP TABLE hotels",
                                  "grand delhi palace", "GRAND DELHI PALACE"])
def test_bad_or_duplicate_hotel_names_are_refused(booking_db, admin_user, name):
    before = booking_db.execute("SELECT COUNT(*) FROM hotels").fetchone()[0]
    with pytest.raises((ValidationError, BusinessRuleError)):
        svc.add_hotel(booking_db, admin_user, 1, name)
    assert booking_db.execute("SELECT COUNT(*) FROM hotels").fetchone()[0] == before


def test_unknown_city_is_refused(booking_db, admin_user):
    with pytest.raises(NotFoundError):
        svc.add_hotel(booking_db, admin_user, 9999, "Lonely Hotel")


def test_rename_keeps_the_same_name_allowed_but_not_another_hotels_name(booking_db, admin_user):
    svc.rename_hotel(booking_db, admin_user, 1, "Grand Delhi Palace")          # same name: fine
    svc.rename_hotel(booking_db, admin_user, 1, "Royal Delhi Palace")
    assert booking_db.execute("SELECT name FROM hotels WHERE id = 1").fetchone()[0] == "Royal Delhi Palace"
    with pytest.raises(BusinessRuleError, match="already exists"):
        svc.rename_hotel(booking_db, admin_user, 2, "royal delhi palace")
    with pytest.raises(NotFoundError):
        svc.rename_hotel(booking_db, admin_user, 9999, "Whatever Hotel")


def test_switching_off_hides_the_hotel_and_it_can_be_switched_on_again(
        booking_db, admin_user, guest_user):
    svc.set_hotel_active(booking_db, admin_user, 1, False)
    assert "Grand Delhi Palace" not in [h.name for h in hotel_service.list_hotels(booking_db, guest_user, 1)]
    assert [h.is_active for h in svc.list_hotels(booking_db, admin_user) if h.id == 1] == [False]
    svc.set_hotel_active(booking_db, admin_user, 1, True)
    assert "Grand Delhi Palace" in [h.name for h in hotel_service.list_hotels(booking_db, guest_user, 1)]


@pytest.mark.parametrize("status", ["BOOKED", "CHECKED_IN"])
def test_hotel_with_open_bookings_cannot_be_switched_off(
        booking_db, admin_user, receptionist_user, guest_user, status):
    booking = make_booking(booking_db, receptionist_user, guest_user.guest_id)
    booking_db.execute("UPDATE bookings SET status = ? WHERE id = ?", (status, booking.id))
    with pytest.raises(BusinessRuleError, match="not finished"):
        svc.set_hotel_active(booking_db, admin_user, 1, False)
    assert booking_db.execute("SELECT is_active FROM hotels WHERE id = 1").fetchone()[0] == 1


@pytest.mark.parametrize("status", ["CANCELLED", "CHECKED_OUT"])
def test_finished_bookings_do_not_block_switching_off(
        booking_db, admin_user, receptionist_user, guest_user, status):
    booking = make_booking(booking_db, receptionist_user, guest_user.guest_id)
    booking_db.execute("UPDATE bookings SET status = ? WHERE id = ?", (status, booking.id))
    svc.set_hotel_active(booking_db, admin_user, 1, False)


def test_only_admin_may_use_hotel_functions(booking_db, receptionist_user, guest_user):
    for who in (receptionist_user, guest_user, None):
        with pytest.raises(PermissionDenied):
            svc.add_hotel(booking_db, who, 1, "Sneaky Hotel")
        with pytest.raises(PermissionDenied):
            svc.rename_hotel(booking_db, who, 1, "Sneaky Hotel")
        with pytest.raises(PermissionDenied):
            svc.set_hotel_active(booking_db, who, 1, False)
        with pytest.raises(PermissionDenied):
            svc.list_hotels(booking_db, who)


def test_changes_are_in_the_audit_log(booking_db, admin_user):
    svc.add_hotel(booking_db, admin_user, 1, "Audit Hotel")
    svc.set_hotel_active(booking_db, admin_user, 1, False)
    actions = [r[0] for r in booking_db.execute(
        "SELECT action FROM audit_log WHERE action LIKE 'HOTEL_%'")]
    assert actions == ["HOTEL_ADDED", "HOTEL_SWITCHED_OFF"]
