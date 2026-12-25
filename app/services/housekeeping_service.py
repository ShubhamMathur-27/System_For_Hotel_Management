"""Cleaning rooms after check-out (BRL-16). Staff only."""
import sqlite3

from app import messages
from app.database.connection import transaction
from app.errors import BusinessRuleError, NotFoundError
from app.models.room import RoomInfo
from app.models.user import User
from app.repositories import hotel_repository, room_repository
from app.rules.permission_rules import AREA_FRONT_DESK, require_area
from app.services import audit_service

STATUS_NEEDS_CLEANING = "Needs Cleaning"
STATUS_AVAILABLE = "Available"


def list_rooms_to_clean(conn: sqlite3.Connection, user: User | None,
                        hotel_id: int) -> list[RoomInfo]:
    """Rooms of a hotel that are waiting to be cleaned."""
    require_area(user, AREA_FRONT_DESK)
    if hotel_repository.find_active_hotel(conn, hotel_id) is None:
        raise NotFoundError(messages.HOTEL_NOT_FOUND)
    rows = room_repository.list_rooms_with_status(conn, hotel_id, STATUS_NEEDS_CLEANING)
    return [RoomInfo.from_row(row) for row in rows]


def mark_cleaned(conn: sqlite3.Connection, user: User | None, room_id: int) -> None:
    """A room that needs cleaning becomes Available again."""
    require_area(user, AREA_FRONT_DESK)
    room = room_repository.find_room(conn, room_id)
    if room is None:
        raise NotFoundError(messages.ROOM_NOT_FOUND)
    if room["status"] != STATUS_NEEDS_CLEANING:
        raise BusinessRuleError(messages.ROOM_NOT_DIRTY)
    with transaction(conn):
        room_repository.set_status(conn, room_id, STATUS_AVAILABLE)
        audit_service.log_action(conn, user.id, user.username, "ROOM_CLEANED", f"room id {room_id}")
