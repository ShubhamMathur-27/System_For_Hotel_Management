import pytest

from app.errors import BusinessRuleError, PermissionDenied, ValidationError
from app.repositories import feedback_repository
from app.services import feedback_service
from tests.services.helpers import make_booking


def finished_booking(db, staff, guest):
    booking = make_booking(db, staff, guest.guest_id)
    db.execute("UPDATE bookings SET status = 'CHECKED_OUT' WHERE id = ?", (booking.id,))
    return booking


def test_guest_can_rate_after_checkout(booking_db, receptionist_user, guest_user):
    booking = finished_booking(booking_db, receptionist_user, guest_user)
    feedback_service.leave_feedback(booking_db, guest_user, booking.id, 5, "4", "Lovely stay")
    row = feedback_repository.find_by_booking(booking_db, booking.id)
    assert (row["overall"], row["cleanliness"], row["comment"]) == (5, 4, "Lovely stay")


def test_feedback_before_checkout_is_refused(booking_db, receptionist_user, guest_user):
    booking = make_booking(booking_db, receptionist_user, guest_user.guest_id)
    with pytest.raises(BusinessRuleError, match="only after check-out"):
        feedback_service.leave_feedback(booking_db, guest_user, booking.id, 5, 5)


def test_second_feedback_is_refused(booking_db, receptionist_user, guest_user):
    booking = finished_booking(booking_db, receptionist_user, guest_user)
    feedback_service.leave_feedback(booking_db, guest_user, booking.id, 5, 5)
    with pytest.raises(BusinessRuleError, match="already given"):
        feedback_service.leave_feedback(booking_db, guest_user, booking.id, 1, 1)


@pytest.mark.parametrize("bad", [0, 6, "x", "", None, 2.5, True, -1])
def test_rating_must_be_1_to_5(booking_db, receptionist_user, guest_user, bad):
    booking = finished_booking(booking_db, receptionist_user, guest_user)
    with pytest.raises(ValidationError):
        feedback_service.leave_feedback(booking_db, guest_user, booking.id, bad, 3)
    with pytest.raises(ValidationError):
        feedback_service.leave_feedback(booking_db, guest_user, booking.id, 3, bad)
    assert feedback_repository.count_all(booking_db) == 0


def test_comment_is_optional_and_limited_to_300(booking_db, receptionist_user, guest_user):
    booking = finished_booking(booking_db, receptionist_user, guest_user)
    with pytest.raises(ValidationError):
        feedback_service.leave_feedback(booking_db, guest_user, booking.id, 3, 3, "x" * 301)
    feedback_service.leave_feedback(booking_db, guest_user, booking.id, 3, 3, "   ")
    assert feedback_repository.find_by_booking(booking_db, booking.id)["comment"] is None


def test_another_guest_cannot_rate(booking_db, receptionist_user, guest_user, other_guest_user):
    booking = finished_booking(booking_db, receptionist_user, guest_user)
    with pytest.raises(PermissionDenied):
        feedback_service.leave_feedback(booking_db, other_guest_user, booking.id, 5, 5)


def test_not_logged_in_is_refused(booking_db):
    with pytest.raises(PermissionDenied):
        feedback_service.leave_feedback(booking_db, None, 1, 5, 5)


def test_staff_may_save_feedback_for_a_guest(booking_db, receptionist_user, guest_user):
    booking = finished_booking(booking_db, receptionist_user, guest_user)
    feedback_service.leave_feedback(booking_db, receptionist_user, booking.id, 4, 4)
    assert feedback_service.has_feedback(booking_db, booking.id)


def test_waiting_list_only_has_finished_stays_without_feedback(
        booking_db, receptionist_user, guest_user):
    done = finished_booking(booking_db, receptionist_user, guest_user)
    make_booking(booking_db, receptionist_user, guest_user.guest_id, room=2)   # still BOOKED
    assert [b.id for b in feedback_service.list_waiting(booking_db, guest_user)] == [done.id]
    feedback_service.leave_feedback(booking_db, guest_user, done.id, 5, 5)
    assert feedback_service.list_waiting(booking_db, guest_user) == []


def test_waiting_list_is_for_guests_only(booking_db, receptionist_user):
    with pytest.raises(PermissionDenied):
        feedback_service.list_waiting(booking_db, receptionist_user)


def test_audit_entry_has_no_comment_text(booking_db, receptionist_user, guest_user):
    booking = finished_booking(booking_db, receptionist_user, guest_user)
    feedback_service.leave_feedback(booking_db, guest_user, booking.id, 5, 5, "secret words")
    rows = booking_db.execute("SELECT details FROM audit_log WHERE action='FEEDBACK_GIVEN'").fetchall()
    assert len(rows) == 1 and "secret words" not in rows[0][0]


def test_hotel_rating_rows_count_reviews_per_hotel(booking_db, receptionist_user, guest_user):
    booking = finished_booking(booking_db, receptionist_user, guest_user)
    feedback_service.leave_feedback(booking_db, guest_user, booking.id, 4, 2, "ok")
    city_id = booking_db.execute("SELECT city_id FROM hotels WHERE id = 1").fetchone()[0]
    rows = {r["hotel_id"]: r for r in feedback_repository.list_hotel_rating_rows(booking_db, city_id)}
    assert rows[1]["review_count"] == 1 and rows[1]["average_overall"] == 4
    assert rows[1]["average_cleanliness"] == 2 and rows[1]["lowest_price_paise"] > 0
    assert all(r["review_count"] == 0 for hid, r in rows.items() if hid != 1)
    assert feedback_repository.list_recent_comments(booking_db, 1, 3) == ["ok"]
