"""Which rooms are free for which dates, and the checks on the dates themselves."""
import sqlite3
from datetime import date

from app import messages
from app.errors import BusinessRuleError, NotFoundError
from app.models.pricing import StayLimits
from app.models.room import RoomInfo
from app.models.user import User
from app.repositories import booking_repository, hotel_repository, room_repository
from app.rules import permission_rules, stay_rules
from app.services import settings_service
from app.utils import clock
from app.utils.dates import format_date

ROOM_UNDER_MAINTENANCE = "Under Maintenance"


def load_stay_limits(conn: sqlite3.Connection) -> StayLimits:
    """Fewest and most nights, from the settings."""
    return StayLimits(settings_service.get_int(conn, "min_nights"),
                      settings_service.get_int(conn, "max_nights"))


def check_check_in_date(check_in: date) -> None:
    """Check-in must not be in the past."""
    stay_rules.check_check_in_not_past(check_in, clock.today())


def check_stay_dates(conn: sqlite3.Connection, check_in: date, check_out: date) -> None:
    """All date rules of a stay: not in the past, check-out after check-in, nights allowed."""
    check_check_in_date(check_in)
    stay_rules.check_stay(check_in, check_out, load_stay_limits(conn))


def get_bookable_room(conn: sqlite3.Connection, room_id: int) -> sqlite3.Row:
    """Return the room row. Unknown room or inactive hotel: NotFoundError. Maintenance: refused."""
    room = room_repository.find_room(conn, room_id)
    if room is None or not room["hotel_is_active"]:
        raise NotFoundError(messages.ROOM_NOT_FOUND)
    if room["status"] == ROOM_UNDER_MAINTENANCE:
        raise BusinessRuleError(messages.ROOM_UNDER_MAINTENANCE)
    return room


def list_free_rooms(conn: sqlite3.Connection, user: User | None, hotel_id: int,
                    check_in: date, check_out: date) -> list[RoomInfo]:
    """Rooms of a hotel that are free for every night of the stay, cheapest first."""
    permission_rules.require_area(user, permission_rules.AREA_SEARCH)
    if hotel_repository.find_active_hotel(conn, hotel_id) is None:
        raise NotFoundError(messages.HOTEL_NOT_FOUND)
    check_stay_dates(conn, check_in, check_out)
    rows = booking_repository.find_free_rooms(conn, hotel_id, format_date(check_in),
                                              format_date(check_out))
    return [RoomInfo.from_row(row) for row in rows]
