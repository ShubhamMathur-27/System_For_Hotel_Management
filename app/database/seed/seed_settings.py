"""First-run data: settings, seasons and services."""
import sqlite3

from app.repositories import service_repository, settings_repository
from app.rules.default_settings import DEFAULT_SEASONS, DEFAULT_SERVICES, DEFAULT_SETTINGS
from app.utils import clock
from app.utils.money import rupees_to_paise


def seed(conn: sqlite3.Connection) -> None:
    """Save the default settings, 2 seasons and 6 services."""
    now_text = clock.now_text()
    for key, value in DEFAULT_SETTINGS.items():
        settings_repository.set_setting(conn, key, str(value), now_text)
    for name, start_md, end_md, percent in DEFAULT_SEASONS:
        settings_repository.add_season(conn, name, start_md, end_md, percent)
    for name, price_rupees in DEFAULT_SERVICES:
        service_repository.add_service(conn, name, rupees_to_paise(price_rupees))
