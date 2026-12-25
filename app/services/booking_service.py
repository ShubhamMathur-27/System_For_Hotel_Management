"""Creating, listing, finding and cancelling bookings."""
import re
import sqlite3

from app import messages
from app.database.connection import transaction
from app.errors import BusinessRuleError, NotFoundError
from app.models.booking import STATUS_CANCELLED, Booking, BookingRequest, NewBooking
from app.models.pricing import RefundSettings
from app.models.user import ROLE_GUEST, User
from app.repositories import booking_repository, guest_repository
from app.rules import overlap_rules, payment_rules, refund_rules, status_rules
from app.rules.permission_rules import (AREA_BOOK_ANY, AREA_BOOK_OWN, AREA_FRONT_DESK,
                                        require_area, require_own_or_staff, require_role)
from app.services import (audit_service, availability_service, payment_service, pricing_service,
                          settings_service)
from app.utils import clock
from app.utils.dates import format_date, nights_between, parse_date
from app.utils.validators import validate_text

_NUMBER_PATTERN = re.compile(r"^BK\d+$", re.IGNORECASE)
_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SEARCH_TEXT_MAX = 60


def _load_refund_settings(conn: sqlite3.Connection) -> RefundSettings:
    """Refund numbers from the settings."""
    return RefundSettings(settings_service.get_int(conn, "refund_full_days"),
                          settings_service.get_int(conn, "refund_half_days"),
                          settings_service.get_int(conn, "refund_half_percent"))


def _ensure_room_free(conn: sqlite3.Connection, request: BookingRequest) -> None:
    """Last check before payment: nobody else took the room in the meantime."""
    for stay in booking_repository.list_active_stays(conn, request.room_id):
        old_in, old_out = parse_date(stay["check_in_date"]), parse_date(stay["check_out_date"])
        if overlap_rules.stays_overlap(request.check_in, request.check_out, old_in, old_out):
            raise BusinessRuleError(messages.ROOM_NOT_FREE)


def _to_new_booking(user: User, request: BookingRequest, price, reference: str) -> NewBooking:
    """Gather everything that is saved for the booking."""
    return NewBooking(
        request.guest_id, request.room_id, format_date(request.check_in),
        format_date(request.check_out),
        nights_between(request.check_in, request.check_out), price.subtotal_paise,
        price.long_stay_discount_paise, price.room_charge_paise, request.advance_paise,
        request.payment_method, reference, user.id, clock.now_text())


def create_booking(conn: sqlite3.Connection, user: User | None, request: BookingRequest) -> Booking:
    """Check everything, take the payment and save the booking. On any error nothing is saved."""
    require_area(user, AREA_BOOK_OWN)
    require_own_or_staff(user, request.guest_id)
    if guest_repository.find_by_id(conn, request.guest_id) is None:
        raise NotFoundError(messages.GUEST_NOT_FOUND)
    availability_service.check_stay_dates(conn, request.check_in, request.check_out)
    room = availability_service.get_bookable_room(conn, request.room_id)
    price = pricing_service.price_room_stay(conn, room, request.check_in, request.check_out)
    payment_rules.check_method(user.role, request.payment_method)
    payment_service.check_advance(conn, price.room_charge_paise, request.advance_paise)
    with transaction(conn):
        _ensure_room_free(conn, request)
        reference = payment_service.charge(request.payment_method, request.advance_paise)
        new_booking = _to_new_booking(user, request, price, reference)
        booking_id = booking_repository.add_booking(conn, new_booking)
        audit_service.log_action(conn, user.id, user.username, "BOOKING_CREATED",
                                 f"booking id {booking_id}")
    return Booking.from_row(booking_repository.find_by_id(conn, booking_id))


def list_my_bookings(conn: sqlite3.Connection, user: User | None) -> list[Booking]:
    """The logged-in guest's own bookings, newest first."""
    require_role(user, (ROLE_GUEST,))
    return [Booking.from_row(row) for row in booking_repository.list_by_guest(conn, user.guest_id)]


def _visible_booking(conn: sqlite3.Connection, user: User | None, booking_id: int) -> Booking:
    """A booking the user may see: guests only their own, staff any."""
    require_area(user, AREA_BOOK_OWN)
    row = booking_repository.find_by_id(conn, booking_id)
    if row is None:
        raise NotFoundError(messages.BOOKING_NOT_FOUND)
    booking = Booking.from_row(row)
    require_own_or_staff(user, booking.guest_id)
    return booking


def get_booking(conn: sqlite3.Connection, user: User | None, booking_id: int) -> Booking:
    """One booking the user may see."""
    return _visible_booking(conn, user, booking_id)


def find_bookings(conn: sqlite3.Connection, user: User | None, text: str) -> list[Booking]:
    """Staff finds bookings by number (BK000001), date (YYYY-MM-DD) or part of name / phone."""
    require_area(user, AREA_BOOK_ANY)
    text = validate_text(text, SEARCH_TEXT_MAX)
    if _NUMBER_PATTERN.match(text):
        rows = booking_repository.search_by_number(conn, text.upper())
    elif _DATE_PATTERN.match(text):
        rows = booking_repository.search_by_night(conn, format_date(parse_date(text)))
    else:
        rows = booking_repository.search_by_guest_text(conn, text)
    return [Booking.from_row(row) for row in rows]


def _refund_for(conn: sqlite3.Connection, booking: Booking) -> int:
    """The refund if this booking is cancelled today. Refuses bookings that cannot be cancelled."""
    if not status_rules.can_change(booking.status, STATUS_CANCELLED):
        raise BusinessRuleError(messages.CANCEL_NOT_ALLOWED)
    days_before = (parse_date(booking.check_in_date) - clock.today()).days
    if days_before < 0:
        raise BusinessRuleError(messages.CANCEL_CHECKIN_PASSED)
    settings = _load_refund_settings(conn)
    return refund_rules.calculate_refund(booking.advance_paise, days_before, settings)


def preview_refund(conn: sqlite3.Connection, user: User | None, booking_id: int) -> int:
    """How much would be refunded if the booking were cancelled now."""
    return _refund_for(conn, _visible_booking(conn, user, booking_id))


def cancel_booking(conn: sqlite3.Connection, user: User | None, booking_id: int) -> Booking:
    """Cancel a BOOKED booking and save the refund by the rule."""
    booking = _visible_booking(conn, user, booking_id)
    refund = _refund_for(conn, booking)
    with transaction(conn):
        booking_repository.mark_cancelled(conn, booking.id, clock.now_text(), refund)
        audit_service.log_action(conn, user.id, user.username, "BOOKING_CANCELLED",
                                 f"booking id {booking.id}")
    return Booking.from_row(booking_repository.find_by_id(conn, booking.id))


def get_booking_as_staff(conn: sqlite3.Connection, user: User | None, booking_id: int) -> Booking:
    """One booking, for front-desk work. Only receptionist and admin."""
    require_area(user, AREA_FRONT_DESK)
    return _visible_booking(conn, user, booking_id)
