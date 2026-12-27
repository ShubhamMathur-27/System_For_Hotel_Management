"""Admin: add hotels, rename them, switch them on or off (never deleted). Admin only."""
import sqlite3

from app import messages
from app.database.connection import transaction
from app.errors import BusinessRuleError, NotFoundError
from app.models.hotel import AdminHotel
from app.models.user import User
from app.repositories import booking_repository, hotel_repository
from app.rules.permission_rules import AREA_ADMIN_SETUP, require_area
from app.services import audit_service
from app.utils.validators import validate_title

NAME_MIN, NAME_MAX = 2, 60


def list_hotels(conn: sqlite3.Connection, user: User | None) -> list[AdminHotel]:
    """Every hotel, also the ones that are switched off."""
    require_area(user, AREA_ADMIN_SETUP)
    return [AdminHotel.from_row(row) for row in hotel_repository.list_all_hotels(conn)]


def check_name(conn: sqlite3.Connection, user: User | None, name, hotel_id: int = 0) -> str:
    """A valid hotel name that no other hotel has (hotel_id = the hotel being renamed)."""
    require_area(user, AREA_ADMIN_SETUP)
    name = validate_title(name, NAME_MIN, NAME_MAX)
    if hotel_repository.name_is_taken(conn, name, hotel_id):
        raise BusinessRuleError(messages.HOTEL_NAME_USED)
    return name


def _get_hotel(conn: sqlite3.Connection, hotel_id: int) -> sqlite3.Row:
    """The hotel (active or not) or NotFoundError."""
    row = hotel_repository.find_hotel(conn, hotel_id)
    if row is None:
        raise NotFoundError(messages.HOTEL_NOT_FOUND)
    return row


def add_hotel(conn: sqlite3.Connection, user: User | None, city_id: int, name: str) -> int:
    """Add a hotel to an existing city. Returns the new hotel id."""
    require_area(user, AREA_ADMIN_SETUP)
    if hotel_repository.find_city(conn, city_id) is None:
        raise NotFoundError(messages.CITY_NOT_FOUND)
    name = check_name(conn, user, name)
    with transaction(conn):
        hotel_id = hotel_repository.add_hotel(conn, city_id, name)
        audit_service.log_action(conn, user.id, user.username, "HOTEL_ADDED", f"hotel {name}")
    return hotel_id


def rename_hotel(conn: sqlite3.Connection, user: User | None, hotel_id: int, name: str) -> None:
    """Give a hotel a new name."""
    require_area(user, AREA_ADMIN_SETUP)
    old = _get_hotel(conn, hotel_id)
    name = check_name(conn, user, name, hotel_id)
    with transaction(conn):
        hotel_repository.rename_hotel(conn, hotel_id, name)
        audit_service.log_action(conn, user.id, user.username, "HOTEL_RENAMED",
                                 f"hotel id {hotel_id}: {old['name']} -> {name}")


def set_hotel_active(conn: sqlite3.Connection, user: User | None, hotel_id: int,
                     active: bool) -> None:
    """Switch a hotel on or off. Off is refused while it has BOOKED or CHECKED_IN bookings."""
    require_area(user, AREA_ADMIN_SETUP)
    hotel = _get_hotel(conn, hotel_id)
    if not active and booking_repository.count_open_bookings_of_hotel(conn, hotel_id) > 0:
        raise BusinessRuleError(messages.HOTEL_HAS_OPEN_BOOKINGS)
    with transaction(conn):
        hotel_repository.set_hotel_active(conn, hotel_id, active)
        action = "HOTEL_SWITCHED_ON" if active else "HOTEL_SWITCHED_OFF"
        audit_service.log_action(conn, user.id, user.username, action, f"hotel {hotel['name']}")
