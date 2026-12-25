"""Guest sign-up, own profile and change password."""
import sqlite3

from app import messages
from app.database.connection import transaction
from app.errors import BusinessRuleError, NotFoundError
from app.models.guest import Guest
from app.models.user import ROLE_GUEST, User
from app.repositories import guest_repository, user_repository
from app.rules.permission_rules import AREA_OWN_ACCOUNT, require_area, require_role
from app.services import audit_service
from app.utils import clock
from app.utils.security import hash_password, verify_password
from app.utils.validators import (validate_email, validate_name, validate_password,
                                  validate_phone, validate_username)


def _find_or_create_guest(conn, name: str, phone: str, email: str) -> tuple[int, bool]:
    """Return (guest id, linked). A walk-in guest with this phone and no login is reused (D-11)."""
    existing = guest_repository.find_by_phone(conn, phone)
    if existing is None:
        return guest_repository.add_guest(conn, name, phone, email, clock.now_text()), False
    if user_repository.find_by_guest_id(conn, existing["id"]):
        raise BusinessRuleError(messages.PHONE_ALREADY_REGISTERED)
    return existing["id"], True


def ensure_username_free(conn: sqlite3.Connection, username: str) -> str:
    """Return the cleaned username if it is valid and not used yet. Used while typing in sign-up."""
    username = validate_username(username)
    if user_repository.find_by_username(conn, username):
        raise BusinessRuleError(messages.USERNAME_TAKEN)
    return username


def ensure_phone_free_for_signup(conn: sqlite3.Connection, phone: str) -> str:
    """Return the cleaned phone if it is valid and does not already have a login.
    (A walk-in guest with this phone and no login is allowed: it gets linked.)"""
    phone = validate_phone(phone)
    existing = guest_repository.find_by_phone(conn, phone)
    if existing is not None and user_repository.find_by_guest_id(conn, existing["id"]):
        raise BusinessRuleError(messages.PHONE_ALREADY_REGISTERED)
    return phone


def sign_up(conn: sqlite3.Connection, name: str, phone: str, email: str,
            username: str, password: str) -> User:
    """Create a guest login. Everything is checked first; nothing is saved on any error."""
    name, email = validate_name(name), validate_email(email)
    phone = ensure_phone_free_for_signup(conn, phone)
    username = ensure_username_free(conn, username)
    password = validate_password(password)
    with transaction(conn):
        guest_id, linked = _find_or_create_guest(conn, name, phone, email)
        password_hash, salt = hash_password(password)
        user_id = user_repository.add_user(conn, username, password_hash, salt,
                                           ROLE_GUEST, clock.now_text(), guest_id)
        details = f"guest id {guest_id}" + (" (linked to existing guest)" if linked else "")
        audit_service.log_action(conn, user_id, username, "SIGNUP", details)
    return User.from_row(user_repository.find_by_id(conn, user_id))


def _my_guest_row(conn: sqlite3.Connection, user: User | None) -> sqlite3.Row:
    """Return the guest row of the logged-in guest."""
    require_role(user, (ROLE_GUEST,))
    row = guest_repository.find_by_id(conn, user.guest_id) if user.guest_id else None
    if row is None:
        raise NotFoundError(messages.PROFILE_NOT_FOUND)
    return row


def get_my_profile(conn: sqlite3.Connection, user: User | None) -> Guest:
    """Return the logged-in guest's own profile (FR-04)."""
    return Guest.from_row(_my_guest_row(conn, user))


def update_my_profile(conn: sqlite3.Connection, user: User | None,
                      name: str, phone: str, email: str) -> Guest:
    """Change the logged-in guest's own name, phone and email (FR-04)."""
    row = _my_guest_row(conn, user)
    name, phone, email = validate_name(name), validate_phone(phone), validate_email(email)
    other = guest_repository.find_by_phone(conn, phone)
    if other is not None and other["id"] != row["id"]:
        raise BusinessRuleError(messages.PHONE_IN_USE)
    with transaction(conn):
        guest_repository.update_guest(conn, row["id"], name, phone, email)
        audit_service.log_action(conn, user.id, user.username, "PROFILE_UPDATED")
    return get_my_profile(conn, user)


def change_password(conn: sqlite3.Connection, user: User | None,
                    old_password: str, new_password: str) -> None:
    """Change the logged-in user's password after checking the old one (FR-05)."""
    require_area(user, AREA_OWN_ACCOUNT)
    row = user_repository.find_by_id(conn, user.id)
    if row is None or not verify_password(old_password, row["password_hash"], row["salt"]):
        raise BusinessRuleError(messages.OLD_PASSWORD_WRONG)
    new_password = validate_password(new_password)
    if new_password == old_password:
        raise BusinessRuleError(messages.PASSWORD_SAME)
    password_hash, salt = hash_password(new_password)
    with transaction(conn):
        user_repository.update_password(conn, user.id, password_hash, salt)
        audit_service.log_action(conn, user.id, user.username, "PASSWORD_CHANGED")
