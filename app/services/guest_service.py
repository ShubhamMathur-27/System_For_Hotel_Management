"""Guest book: staff add, find and update guests and write notes. Guests see their own history."""
import sqlite3

from app import messages
from app.database.connection import transaction
from app.errors import BusinessRuleError, NotFoundError, ValidationError
from app.models.guest import Guest, GuestHistory, GuestNote, StayLine
from app.models.user import User
from app.repositories import guest_repository
from app.rules import permission_rules
from app.rules.permission_rules import AREA_FRONT_DESK, require_area, require_own_or_staff
from app.services import audit_service
from app.utils import clock
from app.utils.validators import validate_email, validate_name, validate_phone, validate_text

MAX_SEARCH_RESULTS = 50
SEARCH_TEXT_MAX = 60
NOTE_MAX = 300


def _guest_row(conn: sqlite3.Connection, guest_id: int) -> sqlite3.Row:
    """Return the guest row or raise NotFoundError."""
    row = guest_repository.find_by_id(conn, guest_id)
    if row is None:
        raise NotFoundError(messages.GUEST_NOT_FOUND)
    return row


def check_phone_free(conn: sqlite3.Connection, user: User | None, phone: str,
                     own_guest_id: int | None = None) -> str:
    """Return the cleaned phone if it is valid and no other guest uses it (checked while typing)."""
    require_area(user, AREA_FRONT_DESK)
    phone = validate_phone(phone)
    other = guest_repository.find_by_phone(conn, phone)
    if other is not None and other["id"] != own_guest_id:
        raise BusinessRuleError(messages.PHONE_IN_USE)
    return phone


def add_walk_in_guest(conn: sqlite3.Connection, user: User | None,
                      name: str, phone: str, email: str) -> Guest:
    """Staff adds a guest who has no login (FR-15)."""
    require_area(user, AREA_FRONT_DESK)
    name, email = validate_name(name), validate_email(email)
    phone = check_phone_free(conn, user, phone)
    with transaction(conn):
        guest_id = guest_repository.add_guest(conn, name, phone, email, clock.now_text())
        audit_service.log_action(conn, user.id, user.username, "GUEST_ADDED", f"guest id {guest_id}")
    return Guest.from_row(guest_repository.find_by_id(conn, guest_id))


def update_guest(conn: sqlite3.Connection, user: User | None, guest_id: int,
                 name: str, phone: str, email: str) -> Guest:
    """Staff changes the name, phone and email of a guest (FR-16). Login data is not touched."""
    require_area(user, AREA_FRONT_DESK)
    _guest_row(conn, guest_id)
    name, email = validate_name(name), validate_email(email)
    phone = check_phone_free(conn, user, phone, own_guest_id=guest_id)
    with transaction(conn):
        guest_repository.update_guest(conn, guest_id, name, phone, email)
        audit_service.log_action(conn, user.id, user.username, "GUEST_UPDATED", f"guest id {guest_id}")
    return Guest.from_row(guest_repository.find_by_id(conn, guest_id))


def get_guest(conn: sqlite3.Connection, user: User | None, guest_id: int) -> Guest:
    """Staff opens one guest."""
    require_area(user, AREA_FRONT_DESK)
    return Guest.from_row(_guest_row(conn, guest_id))


def search_guests(conn: sqlite3.Connection, user: User | None, text: str) -> list[Guest]:
    """Staff finds guests by a part of the name or phone (FR-17). Empty text is refused."""
    require_area(user, AREA_FRONT_DESK)
    text = validate_text(text, SEARCH_TEXT_MAX)
    rows = guest_repository.search_guests(conn, text, MAX_SEARCH_RESULTS)
    return [Guest.from_row(row) for row in rows]


def add_note(conn: sqlite3.Connection, user: User | None, guest_id: int, note: str) -> None:
    """Staff writes a note about a guest, 1-300 characters (FR-18)."""
    require_area(user, AREA_FRONT_DESK)
    _guest_row(conn, guest_id)
    note = validate_text(note, NOTE_MAX)
    with transaction(conn):
        guest_repository.add_note(conn, guest_id, note, user.id, clock.now_text())
        audit_service.log_action(conn, user.id, user.username, "GUEST_NOTE_ADDED", f"guest id {guest_id}")


def list_notes(conn: sqlite3.Connection, user: User | None, guest_id: int) -> list[GuestNote]:
    """Notes of a guest, newest first."""
    require_area(user, AREA_FRONT_DESK)
    _guest_row(conn, guest_id)
    return [GuestNote.from_row(row) for row in guest_repository.list_notes(conn, guest_id)]


def get_history(conn: sqlite3.Connection, user: User | None, guest_id: int) -> GuestHistory:
    """Stays, total spent and loyalty points. A guest may ask only for self; staff for anyone (FR-19)."""
    require_own_or_staff(user, guest_id)
    row = _guest_row(conn, guest_id)
    stays = [StayLine.from_row(r) for r in guest_repository.list_stays(conn, guest_id)]
    return GuestHistory(stays, guest_repository.total_spent_paise(conn, guest_id), row["loyalty_points"])
