"""SQL for the discount_codes table."""
import sqlite3


def add_code(conn: sqlite3.Connection, code: str, percent: int,
             expiry_date: str, usage_limit: int) -> int:
    """Add a discount code and return its id."""
    cursor = conn.execute(
        "INSERT INTO discount_codes (code, percent, expiry_date, usage_limit) VALUES (?, ?, ?, ?)",
        (code, percent, expiry_date, usage_limit))
    return cursor.lastrowid


def find_by_code(conn: sqlite3.Connection, code: str) -> sqlite3.Row | None:
    """The code with exactly this text (codes are saved in capital letters), or None."""
    return conn.execute("SELECT * FROM discount_codes WHERE code = ?", (code,)).fetchone()


def increment_used(conn: sqlite3.Connection, code_id: int) -> None:
    """Count one more use of the code."""
    conn.execute("UPDATE discount_codes SET used_count = used_count + 1 WHERE id = ?", (code_id,))


def list_codes(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """All discount codes."""
    return conn.execute("SELECT * FROM discount_codes ORDER BY id").fetchall()


def find_by_id(conn: sqlite3.Connection, code_id: int) -> sqlite3.Row | None:
    """One code by its id, or None."""
    return conn.execute("SELECT * FROM discount_codes WHERE id = ?", (code_id,)).fetchone()


def update_code(conn: sqlite3.Connection, code_id: int, percent: int,
                expiry_date: str, usage_limit: int) -> None:
    """Save changed percent, expiry date and usage limit."""
    conn.execute("UPDATE discount_codes SET percent = ?, expiry_date = ?, usage_limit = ? "
                 "WHERE id = ?", (percent, expiry_date, usage_limit, code_id))


def set_code_active(conn: sqlite3.Connection, code_id: int, is_active: bool) -> None:
    """Switch a code on or off."""
    conn.execute("UPDATE discount_codes SET is_active = ? WHERE id = ?",
                 (1 if is_active else 0, code_id))
