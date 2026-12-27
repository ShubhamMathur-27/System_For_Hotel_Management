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


def _filter_sql(username: str, date_from: str, date_to: str) -> tuple[str, list]:
    """The WHERE part for the audit viewer. Empty filters are left out."""
    parts, values = [], []
    if username:
        parts.append("username = ? COLLATE NOCASE")
        values.append(username)
    if date_from:
        parts.append("substr(created_at, 1, 10) >= ?")
        values.append(date_from)
    if date_to:
        parts.append("substr(created_at, 1, 10) <= ?")
        values.append(date_to)
    return (" WHERE " + " AND ".join(parts)) if parts else "", values


def count_matching(conn: sqlite3.Connection, username: str, date_from: str, date_to: str) -> int:
    """How many entries match the filters."""
    where, values = _filter_sql(username, date_from, date_to)
    return conn.execute("SELECT COUNT(*) FROM audit_log" + where, values).fetchone()[0]


def list_matching(conn: sqlite3.Connection, username: str, date_from: str, date_to: str,
                  limit: int, offset: int) -> list[sqlite3.Row]:
    """One page of matching entries, newest first."""
    where, values = _filter_sql(username, date_from, date_to)
    return conn.execute(
        "SELECT * FROM audit_log" + where + " ORDER BY id DESC LIMIT ? OFFSET ?",
        values + [limit, offset],
    ).fetchall()
