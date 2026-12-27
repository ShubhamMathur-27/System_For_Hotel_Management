"""Admin: add staff logins and switch logins on or off (never deleted). Admin only."""
import sqlite3

from app import messages
from app.database.connection import transaction
from app.errors import BusinessRuleError, NotFoundError, ValidationError
from app.models.user import ROLE_ADMIN, STAFF_ROLES, User
from app.repositories import user_repository
from app.rules.permission_rules import AREA_ADMIN_SETUP, require_area
from app.services import account_service, audit_service
from app.utils import clock
from app.utils.security import hash_password
from app.utils.validators import validate_password, validate_text

USERNAME_TYPED_MAX = 50


def list_staff(conn: sqlite3.Connection, user: User | None) -> list[User]:
    """All Receptionist and Admin logins."""
    require_area(user, AREA_ADMIN_SETUP)
    return [User.from_row(row) for row in user_repository.list_staff_users(conn)]


def check_new_username(conn: sqlite3.Connection, user: User | None, username: str) -> str:
    """The cleaned username if it is valid and free (asked again at once on the screen)."""
    require_area(user, AREA_ADMIN_SETUP)
    return account_service.ensure_username_free(conn, username)


def add_staff_user(conn: sqlite3.Connection, user: User | None, username: str,
                   password: str, role: str) -> User:
    """Create a Receptionist or Admin login. Nothing is saved if any value is wrong."""
    require_area(user, AREA_ADMIN_SETUP)
    if role not in STAFF_ROLES:
        raise ValidationError(messages.STAFF_ROLE_INVALID)
    username = account_service.ensure_username_free(conn, username)
    password = validate_password(password)
    password_hash, salt = hash_password(password)
    with transaction(conn):
        user_id = user_repository.add_user(conn, username, password_hash, salt, role,
                                           clock.now_text())
        audit_service.log_action(conn, user.id, user.username, "USER_ADDED",
                                 f"user {username}, role {role}")
    return User.from_row(user_repository.find_by_id(conn, user_id))


def _check_can_disable(conn: sqlite3.Connection, admin: User, target: sqlite3.Row) -> None:
    """Refuse to disable yourself or the last active Admin."""
    if target["id"] == admin.id:
        raise BusinessRuleError(messages.CANNOT_DISABLE_SELF)
    is_last_admin = (target["role"] == ROLE_ADMIN and target["is_active"]
                     and user_repository.count_active_admins(conn) <= 1)
    if is_last_admin:
        raise BusinessRuleError(messages.CANNOT_DISABLE_LAST_ADMIN)


def set_user_active(conn: sqlite3.Connection, user: User | None, username: str,
                    active: bool) -> User:
    """Switch a login on or off. The person cannot log in while it is off."""
    require_area(user, AREA_ADMIN_SETUP)
    target = user_repository.find_by_username(conn, validate_text(username, USERNAME_TYPED_MAX))
    if target is None:
        raise NotFoundError(messages.USER_NOT_FOUND)
    if not active:
        _check_can_disable(conn, user, target)
    with transaction(conn):
        user_repository.set_active(conn, target["id"], active)
        action = "USER_ENABLED" if active else "USER_DISABLED"
        audit_service.log_action(conn, user.id, user.username, action, f"user {target['username']}")
    return User.from_row(user_repository.find_by_id(conn, target["id"]))
