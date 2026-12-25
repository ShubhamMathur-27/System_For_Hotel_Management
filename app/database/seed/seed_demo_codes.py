"""Three demo discount codes. Safe to run again: a code that exists is skipped."""
import sqlite3

from app.repositories import discount_repository

# code, percent, expiry date, usage limit
DEMO_CODES = [
    ("WELCOME10", 10, "2027-12-31", 100),
    ("SAVE20", 20, "2027-12-31", 50),
    ("OLD5", 5, "2025-12-31", 10),        # already expired: for testing the "expired" message
]


def seed(conn: sqlite3.Connection) -> None:
    """Add the demo codes that do not exist yet."""
    for code, percent, expiry, limit in DEMO_CODES:
        if discount_repository.find_by_code(conn, code) is None:
            discount_repository.add_code(conn, code, percent, expiry, limit)
