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
