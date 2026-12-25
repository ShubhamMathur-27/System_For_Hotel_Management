"""The stay itself: check-in, services, extending the stay, and who arrives or leaves today."""
import sqlite3
from datetime import date

from app import messages
from app.database.connection import transaction
from app.errors import BusinessRuleError, NotFoundError, ValidationError
from app.models.booking import STATUS_BOOKED, STATUS_CHECKED_IN, Booking, DueToday
from app.models.service_item import NewServiceLine, ServiceItem
from app.models.user import User
from app.repositories import (booking_repository, hotel_repository, room_repository,
                              service_repository)
from app.rules import overlap_rules, status_rules, stay_rules
from app.rules.permission_rules import AREA_FRONT_DESK, require_area
from app.services import audit_service, availability_service, booking_service, pricing_service
from app.utils import clock
from app.utils.dates import format_date, nights_between, parse_date

ROOM_AVAILABLE = "Available"
ROOM_OCCUPIED = "Occupied"
QUANTITY_MIN = 1
QUANTITY_MAX = 20


def check_in(conn: sqlite3.Connection, user: User | None, booking_id: int) -> Booking:
    """Check a guest in: booking BOOKED, date allowed, room Available. The room becomes Occupied."""
    booking = booking_service.get_booking_as_staff(conn, user, booking_id)
    status_rules.check_status_change(booking.status, STATUS_CHECKED_IN)
    stay_rules.check_check_in_allowed(parse_date(booking.check_in_date),
                                      parse_date(booking.check_out_date), clock.today())
    room = room_repository.find_room(conn, booking.room_id)
    if room["status"] != ROOM_AVAILABLE:
        raise BusinessRuleError(messages.ROOM_NOT_AVAILABLE.format(status=room["status"]))
    with transaction(conn):
        booking_repository.set_checked_in(conn, booking.id, clock.now_text())
        room_repository.set_status(conn, booking.room_id, ROOM_OCCUPIED)
        audit_service.log_action(conn, user.id, user.username, "CHECKED_IN",
                                 f"booking id {booking.id}")
    return Booking.from_row(booking_repository.find_by_id(conn, booking.id))


def list_services(conn: sqlite3.Connection, user: User | None) -> list[ServiceItem]:
    """Services that can be added to a stay."""
    require_area(user, AREA_FRONT_DESK)
    return [ServiceItem.from_row(row) for row in service_repository.list_active_services(conn)]


def _check_quantity(quantity) -> None:
    """Quantity is a whole number from 1 to 20."""
    is_number = isinstance(quantity, int) and not isinstance(quantity, bool)
    if not is_number or not QUANTITY_MIN <= quantity <= QUANTITY_MAX:
        raise ValidationError(messages.SERVICE_QTY_INVALID)


def add_service(conn: sqlite3.Connection, user: User | None, booking_id: int,
                service_id: int, quantity: int) -> None:
    """Add food, laundry etc. to a stay in progress. Today's price is saved with the line."""
    booking = booking_service.get_booking_as_staff(conn, user, booking_id)
    if booking.status != STATUS_CHECKED_IN:
        raise BusinessRuleError(messages.STAY_NOT_IN_PROGRESS)
    _check_quantity(quantity)
    service = service_repository.find_service(conn, service_id)
    if service is None:
        raise NotFoundError(messages.SERVICE_NOT_FOUND)
    if not service["is_active"]:
        raise BusinessRuleError(messages.SERVICE_NOT_ACTIVE)
    line = NewServiceLine(booking.id, service_id, quantity, service["price_paise"],
                          clock.now_text(), user.id)
    with transaction(conn):
        service_repository.add_booking_service(conn, line)
        audit_service.log_action(conn, user.id, user.username, "SERVICE_ADDED",
                                 f"booking id {booking.id}, service id {service_id} x {quantity}")


def _ensure_free_for_longer_stay(conn: sqlite3.Connection, booking: Booking, new_out: date) -> None:
    """No other booking of the room may share a night with the longer stay."""
    check_in_date = parse_date(booking.check_in_date)
    for other in booking_repository.list_other_active_stays(conn, booking.room_id, booking.id):
        if overlap_rules.stays_overlap(check_in_date, new_out, parse_date(other["check_in_date"]),
                                       parse_date(other["check_out_date"])):
            raise BusinessRuleError(messages.ROOM_NOT_FREE)


def check_extension(conn: sqlite3.Connection, booking: Booking, new_check_out: date) -> None:
    """The new check-out must be later than the current one and within the night limits."""
    if new_check_out <= parse_date(booking.check_out_date):
        raise ValidationError(messages.EXTEND_DATE_INVALID.format(date=booking.check_out_date))
    stay_rules.check_stay(parse_date(booking.check_in_date), new_check_out,
                          availability_service.load_stay_limits(conn))


def extend_stay(conn: sqlite3.Connection, user: User | None, booking_id: int,
                new_check_out: date) -> Booking:
    """Move the check-out date later (BOOKED or CHECKED_IN). Overlap and price are checked again."""
    booking = booking_service.get_booking_as_staff(conn, user, booking_id)
    if booking.status not in (STATUS_BOOKED, STATUS_CHECKED_IN):
        raise BusinessRuleError(messages.EXTEND_NOT_ALLOWED)
    check_extension(conn, booking, new_check_out)
    check_in_date = parse_date(booking.check_in_date)
    _ensure_free_for_longer_stay(conn, booking, new_check_out)
    room = room_repository.find_room(conn, booking.room_id)
    price = pricing_service.price_room_stay(conn, room, check_in_date, new_check_out)
    with transaction(conn):
        booking_repository.update_stay_dates(
            conn, booking.id, format_date(new_check_out),
            nights_between(check_in_date, new_check_out),
            price.subtotal_paise, price.long_stay_discount_paise, price.room_charge_paise)
        audit_service.log_action(conn, user.id, user.username, "STAY_EXTENDED",
                                 f"booking id {booking.id} until {format_date(new_check_out)}")
    return Booking.from_row(booking_repository.find_by_id(conn, booking.id))


def list_due_today(conn: sqlite3.Connection, user: User | None, hotel_id: int) -> DueToday:
    """Today's arrivals (BOOKED) and departures (CHECKED_IN, due today or overdue) of one hotel."""
    require_area(user, AREA_FRONT_DESK)
    if hotel_repository.find_active_hotel(conn, hotel_id) is None:
        raise NotFoundError(messages.HOTEL_NOT_FOUND)
    today = format_date(clock.today())
    arrivals = booking_repository.list_arrivals(conn, hotel_id, today)
    departures = booking_repository.list_departures(conn, hotel_id, today)
    return DueToday([Booking.from_row(r) for r in arrivals],
                    [Booking.from_row(r) for r in departures])
