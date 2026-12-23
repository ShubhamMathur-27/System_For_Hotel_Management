"""First-run data: one Admin and one Receptionist. Names and passwords come from .env."""
import sqlite3

from app import messages
from app.config import app_config
from app.errors import BusinessRuleError
from app.repositories import user_repository
from app.utils import clock
from app.utils.security import hash_password
from app.utils.validators import validate_password, validate_username


def _add_staff(conn: sqlite3.Connection, username: str, password: str, role: str) -> None:
    """Check the values, hash the password and save the user."""
    password_hash, salt = hash_password(validate_password(password))
    user_repository.add_user(conn, validate_username(username), password_hash, salt,
                             role, clock.now_text())


def seed(conn: sqlite3.Connection) -> None:
    """Create the Admin and the Receptionist from the .env values."""
    admin_name = app_config.get_value("ADMIN_USERNAME", "admin")
    admin_password = app_config.get_value("ADMIN_PASSWORD")
    desk_name = app_config.get_value("RECEPTIONIST_USERNAME", "reception")
    desk_password = app_config.get_value("RECEPTIONIST_PASSWORD")
    if not admin_password or not desk_password:
        raise BusinessRuleError(messages.SEED_PASSWORD_MISSING)
    if admin_name.lower() == desk_name.lower():
        raise BusinessRuleError(messages.SEED_USERS_SAME)
    _add_staff(conn, admin_name, admin_password, "ADMIN")
    _add_staff(conn, desk_name, desk_password, "RECEPTIONIST")
