"""SQL for the audit_log table."""
import sqlite3


def add_entry(conn: sqlite3.Connection, user_id: int | None, username: str | None,
              action: str, details: str, created_at: str) -> int:
    """Save one audit entry and return its id."""
    cursor = conn.execute(
        "INSERT INTO audit_log (user_id, username, action, details, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (user_id, username, action, details, created_at),
    )
    return cursor.lastrowid


def list_entries(conn: sqlite3.Connection, limit: int = 50) -> list[sqlite3.Row]:
    """Return the newest entries first."""
    return conn.execute(
        "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
