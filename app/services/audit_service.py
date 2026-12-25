"""Saves the audit log: who did what and when."""
import re
import sqlite3

from app.repositories import audit_repository
from app.utils import clock

# Details that look like "password=..." are a programming mistake: never log secrets.
_SECRET_PATTERN = re.compile(r"(password|passwd|api[_-]?key|secret|token)\s*[=:]", re.IGNORECASE)


def log_action(conn: sqlite3.Connection, user_id: int | None, username: str | None,
               action: str, details: str = "") -> None:
    """Save one audit entry. Refuses details that look like they contain a secret."""
    if _SECRET_PATTERN.search(details):
        raise ValueError("Audit details must never contain passwords or keys.")
    audit_repository.add_entry(conn, user_id, username, action, details, clock.now_text())
