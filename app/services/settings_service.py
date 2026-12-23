"""Reads business settings (numbers the Admin can change). Other code never reads the table directly."""
import sqlite3

from app import messages
from app.errors import BusinessRuleError, NotFoundError
from app.repositories import settings_repository


def get_text(conn: sqlite3.Connection, key: str) -> str:
    """Return a setting as text. Unknown key raises NotFoundError."""
    value = settings_repository.get_setting(conn, key)
    if value is None:
        raise NotFoundError(messages.SETTING_UNKNOWN.format(name=key))
    return value


def get_int(conn: sqlite3.Connection, key: str) -> int:
    """Return a setting as a whole number."""
    value = get_text(conn, key)
    try:
        return int(value)
    except ValueError:
        raise BusinessRuleError(messages.SETTING_INVALID)


def get_all(conn: sqlite3.Connection) -> dict[str, str]:
    """Return all settings as {key: text value}."""
    return settings_repository.list_settings(conn)
