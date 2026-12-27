"""Admin: room types, prices and rooms. Admin only."""
import re
import sqlite3

from app import messages
from app.database.connection import transaction
from app.errors import BusinessRuleError, NotFoundError, ValidationError
from app.models.room import AdminRoom, RoomTypeInfo
from app.models.user import User
from app.repositories import booking_repository, hotel_repository, room_repository
from app.rules import setting_rules
from app.rules.permission_rules import AREA_ADMIN_SETUP, require_area
from app.services import audit_service
from app.services.room_service import MAX_FLOOR, MIN_FLOOR
from app.utils import clock
from app.utils.validators import validate_title

TYPE_NAME_MIN, TYPE_NAME_MAX = 2, 30
STATUS_AVAILABLE, STATUS_OCCUPIED, STATUS_MAINTENANCE = "Available", "Occupied", "Under Maintenance"
_ROOM_NUMBER = re.compile(r"^[A-Za-z0-9]{1,10}$")


def _check_hotel(conn: sqlite3.Connection, hotel_id: int) -> None:
    """The hotel must exist (active or not)."""
    if hotel_repository.find_hotel(conn, hotel_id) is None:
        raise NotFoundError(messages.HOTEL_NOT_FOUND)


def list_room_types(conn: sqlite3.Connection, user: User | None,
                    hotel_id: int) -> list[RoomTypeInfo]:
    """All room types of a hotel with their prices."""
    require_area(user, AREA_ADMIN_SETUP)
    _check_hotel(conn, hotel_id)
    return [RoomTypeInfo.from_row(row) for row in room_repository.list_room_types(conn, hotel_id)]


def check_type_name(conn: sqlite3.Connection, user: User | None, hotel_id: int, name) -> str:
    """A valid room type name that the hotel does not have yet."""
    require_area(user, AREA_ADMIN_SETUP)
    name = validate_title(name, TYPE_NAME_MIN, TYPE_NAME_MAX)
    if room_repository.room_type_name_taken(conn, hotel_id, name):
        raise BusinessRuleError(messages.ROOM_TYPE_NAME_USED)
    return name


def add_room_type(conn: sqlite3.Connection, user: User | None, hotel_id: int,
                  name: str, price_paise: int) -> int:
    """Add a room type with its base price per night. Returns its id."""
    require_area(user, AREA_ADMIN_SETUP)
    _check_hotel(conn, hotel_id)
    name = check_type_name(conn, user, hotel_id, name)
    setting_rules.check_price_paise(price_paise)
    with transaction(conn):
        type_id = room_repository.add_room_type(conn, hotel_id, name, price_paise)
        audit_service.log_action(conn, user.id, user.username, "ROOM_TYPE_ADDED",
                                 f"hotel id {hotel_id}: {name} at {price_paise} paise")
    return type_id


def change_room_type_price(conn: sqlite3.Connection, user: User | None, room_type_id: int,
                           price_paise: int) -> None:
    """Change the base price. New bookings use it; old bookings keep their saved charge."""
    require_area(user, AREA_ADMIN_SETUP)
    room_type = room_repository.find_room_type(conn, room_type_id)
    if room_type is None:
        raise NotFoundError(messages.ROOM_TYPE_NOT_FOUND)
    setting_rules.check_price_paise(price_paise)
    with transaction(conn):
        room_repository.update_room_type_price(conn, room_type_id, price_paise)
        audit_service.log_action(
            conn, user.id, user.username, "PRICE_CHANGED",
            f"room type id {room_type_id}: {room_type['base_price_paise']} -> {price_paise} paise")


def list_rooms(conn: sqlite3.Connection, user: User | None, hotel_id: int) -> list[AdminRoom]:
    """All rooms of a hotel."""
    require_area(user, AREA_ADMIN_SETUP)
    _check_hotel(conn, hotel_id)
    return [AdminRoom.from_row(row) for row in room_repository.list_rooms_of_hotel(conn, hotel_id)]


def check_room_number(conn: sqlite3.Connection, user: User | None, hotel_id: int, room_number,
                      except_room_id: int = 0) -> str:
    """A valid room number that no other room of the hotel has. Returns the cleaned number."""
    require_area(user, AREA_ADMIN_SETUP)
    number = str(room_number if room_number is not None else "").strip()
    if not _ROOM_NUMBER.match(number):
        raise ValidationError(messages.ROOM_NUMBER_INVALID)
    if room_repository.room_number_taken(conn, hotel_id, number, except_room_id):
        raise BusinessRuleError(messages.ROOM_NUMBER_USED)
    return number


def check_floor_text(text) -> str:
    """Typed floor as text -> the floor number as text, or ValidationError (1 to 20)."""
    try:
        floor = int(str(text).strip())
    except ValueError:
        raise ValidationError(messages.FLOOR_INVALID)
    if not MIN_FLOOR <= floor <= MAX_FLOOR:
        raise ValidationError(messages.FLOOR_INVALID)
    return str(floor)


def _check_room_values(conn: sqlite3.Connection, user: User, hotel_id: int, room_number, floor,
                       except_room_id: int = 0) -> str:
    """A valid, unused room number and a floor from 1 to 20. Returns the cleaned number."""
    number = check_room_number(conn, user, hotel_id, room_number, except_room_id)
    if isinstance(floor, bool) or not isinstance(floor, int) or not MIN_FLOOR <= floor <= MAX_FLOOR:
        raise ValidationError(messages.FLOOR_INVALID)
    return number


def add_room(conn: sqlite3.Connection, user: User | None, hotel_id: int, room_type_id: int,
             room_number: str, floor: int) -> int:
    """Add a room (status Available) to a hotel. Returns its id."""
    require_area(user, AREA_ADMIN_SETUP)
    _check_hotel(conn, hotel_id)
    room_type = room_repository.find_room_type(conn, room_type_id)
    if room_type is None:
        raise NotFoundError(messages.ROOM_TYPE_NOT_FOUND)
    if room_type["hotel_id"] != hotel_id:
        raise BusinessRuleError(messages.ROOM_TYPE_OTHER_HOTEL)
    number = _check_room_values(conn, user, hotel_id, room_number, floor)
    with transaction(conn):
        room_id = room_repository.add_room(conn, hotel_id, room_type_id, number, floor)
        audit_service.log_action(conn, user.id, user.username, "ROOM_ADDED",
                                 f"hotel id {hotel_id}: room {number}")
    return room_id


def _get_room(conn: sqlite3.Connection, room_id: int) -> sqlite3.Row:
    """The room or NotFoundError."""
    row = room_repository.find_room_row(conn, room_id)
    if row is None:
        raise NotFoundError(messages.ROOM_NOT_FOUND)
    return row


def update_room(conn: sqlite3.Connection, user: User | None, room_id: int,
                room_number: str, floor: int) -> None:
    """Change the number and floor of a room."""
    require_area(user, AREA_ADMIN_SETUP)
    room = _get_room(conn, room_id)
    number = _check_room_values(conn, user, room["hotel_id"], room_number, floor, room_id)
    with transaction(conn):
        room_repository.update_room(conn, room_id, number, floor)
        audit_service.log_action(conn, user.id, user.username, "ROOM_UPDATED", f"room id {room_id}")


def set_maintenance(conn: sqlite3.Connection, user: User | None, room_id: int, on: bool) -> int:
    """Put a room under maintenance (refused if Occupied) or make it Available again.
    Returns how many future bookings the room has, so the screen can warn."""
    require_area(user, AREA_ADMIN_SETUP)
    room = _get_room(conn, room_id)
    if on and room["status"] == STATUS_OCCUPIED:
        raise BusinessRuleError(messages.ROOM_OCCUPIED)
    if not on and room["status"] != STATUS_MAINTENANCE:
        raise BusinessRuleError(messages.ROOM_NOT_IN_MAINTENANCE)
    with transaction(conn):
        room_repository.set_status(conn, room_id, STATUS_MAINTENANCE if on else STATUS_AVAILABLE)
        action = "ROOM_MAINTENANCE_ON" if on else "ROOM_MAINTENANCE_OFF"
        audit_service.log_action(conn, user.id, user.username, action, f"room id {room_id}")
    today = clock.today().isoformat()
    return booking_repository.count_future_bookings_of_room(conn, room_id, today)
