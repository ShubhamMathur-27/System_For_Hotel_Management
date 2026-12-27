"""Feedback after a stay (AC-11): only after check-out, once per booking, ratings 1-5."""
import sqlite3

from app import messages
from app.errors import BusinessRuleError
from app.models.booking import STATUS_CHECKED_OUT, Booking
from app.models.user import ROLE_GUEST, User
from app.repositories import feedback_repository
from app.rules.permission_rules import (AREA_BOOK_OWN, require_area, require_own_or_staff,
                                        require_role)
from app.services import audit_service, booking_service
from app.utils import clock
from app.utils.validators import validate_rating, validate_text

COMMENT_MAX = 300


def _clean_comment(comment) -> str | None:
    """Comment: optional, at most 300 characters."""
    text = validate_text(comment, COMMENT_MAX, allow_empty=True)
    return text or None


def leave_feedback(conn: sqlite3.Connection, user: User | None, booking_id: int,
                   overall, cleanliness, comment=None) -> None:
    """Save feedback. The guest of the booking (or staff) may do it, once, after check-out."""
    require_area(user, AREA_BOOK_OWN)
    booking = booking_service.get_booking(conn, user, booking_id)
    require_own_or_staff(user, booking.guest_id)
    if booking.status != STATUS_CHECKED_OUT:
        raise BusinessRuleError(messages.FEEDBACK_TOO_EARLY)
    overall_value = validate_rating(overall)
    cleanliness_value = validate_rating(cleanliness)
    comment_value = _clean_comment(comment)
    if feedback_repository.find_by_booking(conn, booking_id) is not None:
        raise BusinessRuleError(messages.FEEDBACK_DUPLICATE)
    feedback_repository.add_feedback(conn, booking_id, overall_value, cleanliness_value,
                                     comment_value, clock.now_text())
    audit_service.log_action(conn, user.id, user.username, "FEEDBACK_GIVEN",
                             f"booking id {booking_id}")


def has_feedback(conn: sqlite3.Connection, booking_id: int) -> bool:
    """True if the booking already has feedback."""
    return feedback_repository.find_by_booking(conn, booking_id) is not None


def list_waiting(conn: sqlite3.Connection, user: User | None) -> list[Booking]:
    """The logged-in guest's finished stays that still need feedback."""
    require_role(user, (ROLE_GUEST,))
    rows = feedback_repository.list_waiting_by_guest(conn, user.guest_id)
    return [Booking.from_row(row) for row in rows]
