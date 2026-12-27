"""SQL and SQLite calls for backups. No other file talks to a backup database."""
import sqlite3
from pathlib import Path


def copy_database(source: sqlite3.Connection, target: sqlite3.Connection) -> None:
    """Copy a whole database with SQLite's own backup feature (safe while it is in use)."""
    source.backup(target)


def open_read_only(path: Path) -> sqlite3.Connection:
    """Open a database file for reading only (it can never be changed through this)."""
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)


def integrity_is_ok(conn: sqlite3.Connection) -> bool:
    """True if SQLite finds the file healthy. Raises sqlite3.DatabaseError for a non-database."""
    return conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def list_table_names(conn: sqlite3.Connection) -> list[str]:
    """The names of the tables in a database."""
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return [row[0] for row in rows]


def has_active_admin(conn: sqlite3.Connection, user_id: int, username: str) -> bool:
    """True if this database has this user as an active Admin."""
    row = conn.execute(
        "SELECT 1 FROM users WHERE id = ? AND username = ? AND role = 'ADMIN' AND is_active = 1",
        (user_id, username),
    ).fetchone()
    return row is not None
