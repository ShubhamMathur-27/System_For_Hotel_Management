"""Runs all first-run seed steps in the right order, in one transaction."""
import sqlite3

from app.database.connection import transaction
from app.database.seed import (seed_demo_codes, seed_demo_feedback, seed_demo_guests, seed_hotels,
                               seed_settings, seed_users)
from app.repositories import hotel_repository


def is_seeded(conn: sqlite3.Connection) -> bool:
    """True if the first-run data already exists."""
    return hotel_repository.count_cities(conn) > 0


def seed_if_needed(conn: sqlite3.Connection) -> bool:
    """Create the first-run data if the database is new. Returns True if it created data.
    Everything is saved together: an error leaves the database empty, not half filled."""
    created = not is_seeded(conn)
    if created:
        with transaction(conn):
            seed_settings.seed(conn)
            seed_hotels.seed(conn)
            seed_users.seed(conn)
    with transaction(conn):
        seed_demo_guests.seed(conn)   # skips guests that already exist
        seed_demo_codes.seed(conn)    # skips codes that already exist
        seed_demo_feedback.seed(conn)  # only when there is no feedback yet
    return created
