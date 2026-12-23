"""Searching the rooms of one hotel. Any logged-in role may do this."""
import sqlite3

from app import messages
from app.errors import NotFoundError, ValidationError
from app.models.room import RoomInfo
from app.models.user import User
from app.repositories import hotel_repository, room_repository
from app.rules import permission_rules

MIN_FLOOR = 1
MAX_FLOOR = 20


def _check_hotel(conn: sqlite3.Connection, user: User | None, hotel_id: int) -> None:
    """Allow only logged-in users and only active hotels."""
    permission_rules.require_area(user, permission_rules.AREA_SEARCH)
    if hotel_repository.find_active_hotel(conn, hotel_id) is None:
        raise NotFoundError(messages.HOTEL_NOT_FOUND)


def _check_price(price_paise) -> None:
    """A price filter must be a whole number of paise, not negative."""
    if price_paise is None:
        return
    if isinstance(price_paise, bool) or not isinstance(price_paise, int):
        raise ValidationError(messages.INVALID_AMOUNT)
    if price_paise < 0:
        raise ValidationError(messages.PRICE_NEGATIVE)


def check_price_range(min_price_paise: int | None, max_price_paise: int | None) -> None:
    """The minimum price must not be bigger than the maximum price (when both are given)."""
    if min_price_paise is not None and max_price_paise is not None and min_price_paise > max_price_paise:
        raise ValidationError(messages.PRICE_RANGE_INVALID)


def _check_floor(floor) -> None:
    """A floor filter must be a whole number from 1 to 20."""
    if floor is None:
        return
    if isinstance(floor, bool) or not isinstance(floor, int) or not MIN_FLOOR <= floor <= MAX_FLOOR:
        raise ValidationError(messages.FLOOR_INVALID)


def room_type_names(conn: sqlite3.Connection, user: User | None, hotel_id: int) -> list[str]:
    """Room type names of a hotel (for the filter list)."""
    _check_hotel(conn, user, hotel_id)
    return room_repository.list_room_type_names(conn, hotel_id)


def search_rooms(conn: sqlite3.Connection, user: User | None, hotel_id: int,
                 room_type: str | None = None, min_price_paise: int | None = None,
                 max_price_paise: int | None = None, floor: int | None = None,
                 sort: str = "asc") -> list[RoomInfo]:
    """Rooms of a hotel, filtered, sorted by price. A filter set to None is skipped."""
    _check_hotel(conn, user, hotel_id)
    _check_price(min_price_paise)
    _check_price(max_price_paise)
    check_price_range(min_price_paise, max_price_paise)
    _check_floor(floor)
    if sort not in ("asc", "desc"):
        raise ValidationError(messages.SORT_INVALID)
    if room_type is not None and room_type not in room_repository.list_room_type_names(conn, hotel_id):
        raise ValidationError(messages.ROOM_TYPE_UNKNOWN)
    rows = room_repository.search_rooms(conn, hotel_id, room_type, min_price_paise,
                                        max_price_paise, floor, sort == "desc")
    return [RoomInfo.from_row(row) for row in rows]
