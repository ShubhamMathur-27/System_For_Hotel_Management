"""SQL for the users table (more functions are added in phase 2)."""
import sqlite3


def add_user(conn: sqlite3.Connection, username: str, password_hash: str, salt: str,
             role: str, created_at: str, guest_id: int | None = None) -> int:
    """Add a user login and return its id."""
    cursor = conn.execute(
        "INSERT INTO users (username, password_hash, salt, role, guest_id, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (username, password_hash, salt, role, guest_id, created_at),
    )
    return cursor.lastrowid


def find_by_username(conn: sqlite3.Connection, username: str) -> sqlite3.Row | None:
    """Return the user row with this username (any letter case), or None."""
    return conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def find_by_id(conn: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    """Return the user row with this id, or None."""
    return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def find_by_guest_id(conn: sqlite3.Connection, guest_id: int) -> sqlite3.Row | None:
    """Return the login linked to this guest, or None if the guest has no login."""
    return conn.execute("SELECT * FROM users WHERE guest_id = ?", (guest_id,)).fetchone()


def update_password(conn: sqlite3.Connection, user_id: int, password_hash: str, salt: str) -> None:
    """Save a new password hash and salt."""
    conn.execute(
        "UPDATE users SET password_hash = ?, salt = ? WHERE id = ?",
        (password_hash, salt, user_id),
    )


def count_users(conn: sqlite3.Connection) -> int:
    """How many users exist."""
    return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]


def first_user_id(conn: sqlite3.Connection) -> int | None:
    """The lowest user id (the admin created first), or None."""
    return conn.execute("SELECT MIN(id) FROM users").fetchone()[0]


def list_staff_users(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """All Receptionist and Admin logins, in name order."""
    return conn.execute(
        "SELECT * FROM users WHERE role IN ('RECEPTIONIST', 'ADMIN') ORDER BY username").fetchall()


def set_active(conn: sqlite3.Connection, user_id: int, is_active: bool) -> None:
    """Switch a login on or off (logins are never deleted)."""
    conn.execute("UPDATE users SET is_active = ? WHERE id = ?", (1 if is_active else 0, user_id))


def count_active_admins(conn: sqlite3.Connection) -> int:
    """How many Admin logins are switched on."""
    return conn.execute(
        "SELECT COUNT(*) FROM users WHERE role = 'ADMIN' AND is_active = 1").fetchone()[0]
