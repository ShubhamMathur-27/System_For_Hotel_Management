"""Admin: change the business numbers and the seasons. Admin only.
New values apply to new bookings and bills; saved bookings and invoices keep their own numbers."""
import sqlite3

from app import messages
from app.database.connection import transaction
from app.errors import BusinessRuleError, NotFoundError
from app.models.setting import AdminSeason, SettingLine
from app.models.user import User
from app.repositories import settings_repository
from app.rules import setting_rules
from app.rules.permission_rules import AREA_ADMIN_SETUP, require_area
from app.services import audit_service, settings_service
from app.utils import clock
from app.utils.validators import validate_title

SEASON_NAME_MIN, SEASON_NAME_MAX = 2, 30


def list_settings(conn: sqlite3.Connection, user: User | None) -> list[SettingLine]:
    """Every changeable setting with its label and saved value."""
    require_area(user, AREA_ADMIN_SETUP)
    saved = settings_service.get_all(conn)
    return [SettingLine(key, spec.label, spec.kind, saved[key])
            for key, spec in setting_rules.SETTING_SPECS.items() if key in saved]


def check_setting_value(conn: sqlite3.Connection, user: User | None, key: str, text) -> str:
    """The cleaned value for a setting, or ValidationError (asked again at once on the screen)."""
    require_area(user, AREA_ADMIN_SETUP)
    return setting_rules.check_setting(key, text, settings_service.get_all(conn))


def change_setting(conn: sqlite3.Connection, user: User | None, key: str, text) -> str:
    """Check and save one setting. `text` is in the saved unit (paise for money).
    Returns the saved value."""
    saved = settings_service.get_all(conn)
    value = check_setting_value(conn, user, key, text)
    with transaction(conn):
        settings_repository.set_setting(conn, key, value, clock.now_text())
        audit_service.log_action(conn, user.id, user.username, "SETTING_CHANGED",
                                 f"{key}: {saved.get(key)} -> {value}")
    return value


def list_seasons(conn: sqlite3.Connection, user: User | None) -> list[AdminSeason]:
    """Every season, also the ones that are switched off."""
    require_area(user, AREA_ADMIN_SETUP)
    return [AdminSeason.from_row(row) for row in settings_repository.list_all_seasons(conn)]


def check_season_name(conn: sqlite3.Connection, user: User | None, name, season_id: int = 0) -> str:
    """A valid season name that no other season has."""
    require_area(user, AREA_ADMIN_SETUP)
    name = validate_title(name, SEASON_NAME_MIN, SEASON_NAME_MAX)
    if settings_repository.season_name_taken(conn, name, season_id):
        raise BusinessRuleError(messages.SEASON_NAME_USED)
    return name


def _clean_season(conn: sqlite3.Connection, user: User, name, start, end, percent,
                  season_id: int = 0) -> tuple[str, str, str, int]:
    """Valid season values (the name must not be used by another season)."""
    return (check_season_name(conn, user, name, season_id), setting_rules.check_season_day(start),
            setting_rules.check_season_day(end), setting_rules.check_season_percent(percent))


def _overlapping_names(conn: sqlite3.Connection, start: str, end: str,
                       season_id: int = 0) -> list[str]:
    """Names of the other active seasons that share a day with this one (a warning only)."""
    return [row["name"] for row in settings_repository.list_seasons(conn)
            if row["id"] != season_id
            and setting_rules.seasons_overlap((start, end), (row["start_md"], row["end_md"]))]


def add_season(conn: sqlite3.Connection, user: User | None, name: str, start: str, end: str,
               percent: int) -> list[str]:
    """Add a season. Returns the names of overlapping seasons (percents are added, BRL-04)."""
    require_area(user, AREA_ADMIN_SETUP)
    name, start, end, percent = _clean_season(conn, user, name, start, end, percent)
    overlaps = _overlapping_names(conn, start, end)
    with transaction(conn):
        settings_repository.add_season(conn, name, start, end, percent)
        audit_service.log_action(conn, user.id, user.username, "SEASON_ADDED",
                                 f"{name} {start} to {end}, {percent} percent")
    return overlaps


def update_season(conn: sqlite3.Connection, user: User | None, season_id: int, name: str,
                  start: str, end: str, percent: int) -> list[str]:
    """Change a season. Returns the names of overlapping seasons."""
    require_area(user, AREA_ADMIN_SETUP)
    if settings_repository.find_season(conn, season_id) is None:
        raise NotFoundError(messages.SEASON_NOT_FOUND)
    name, start, end, percent = _clean_season(conn, user, name, start, end, percent, season_id)
    overlaps = _overlapping_names(conn, start, end, season_id)
    with transaction(conn):
        settings_repository.update_season(conn, season_id, name, start, end, percent)
        audit_service.log_action(conn, user.id, user.username, "SEASON_CHANGED",
                                 f"season id {season_id}: {start} to {end}, {percent} percent")
    return overlaps


def set_season_active(conn: sqlite3.Connection, user: User | None, season_id: int,
                      active: bool) -> None:
    """Switch a season on or off."""
    require_area(user, AREA_ADMIN_SETUP)
    if settings_repository.find_season(conn, season_id) is None:
        raise NotFoundError(messages.SEASON_NOT_FOUND)
    with transaction(conn):
        settings_repository.set_season_active(conn, season_id, active)
        action = "SEASON_SWITCHED_ON" if active else "SEASON_SWITCHED_OFF"
        audit_service.log_action(conn, user.id, user.username, action, f"season id {season_id}")
