"""SQL for the settings and seasons tables."""
import sqlite3


def get_setting(conn: sqlite3.Connection, key: str) -> str | None:
    """Return the saved value of a setting, or None if the key does not exist."""
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_setting(conn: sqlite3.Connection, key: str, value: str, updated_at: str) -> None:
    """Insert a setting, or change it if the key already exists."""
    conn.execute(
        "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
        (key, value, updated_at),
    )


def list_settings(conn: sqlite3.Connection) -> dict[str, str]:
    """Return all settings as {key: value}."""
    rows = conn.execute("SELECT key, value FROM settings ORDER BY key").fetchall()
    return {row["key"]: row["value"] for row in rows}


def add_season(conn: sqlite3.Connection, name: str, start_md: str, end_md: str, percent: int) -> int:
    """Add a season and return its id."""
    cursor = conn.execute(
        "INSERT INTO seasons (name, start_md, end_md, percent_change) VALUES (?, ?, ?, ?)",
        (name, start_md, end_md, percent),
    )
    return cursor.lastrowid


def list_seasons(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Return all active seasons."""
    return conn.execute("SELECT * FROM seasons WHERE is_active = 1 ORDER BY id").fetchall()


def list_all_seasons(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Every season, also switched off ones."""
    return conn.execute("SELECT * FROM seasons ORDER BY id").fetchall()


def find_season(conn: sqlite3.Connection, season_id: int) -> sqlite3.Row | None:
    """One season, or None."""
    return conn.execute("SELECT * FROM seasons WHERE id = ?", (season_id,)).fetchone()


def season_name_taken(conn: sqlite3.Connection, name: str, except_season_id: int = 0) -> bool:
    """True if another season has this name (capital letters do not matter)."""
    row = conn.execute("SELECT 1 FROM seasons WHERE LOWER(name) = LOWER(?) AND id != ?",
                       (name, except_season_id)).fetchone()
    return row is not None


def update_season(conn: sqlite3.Connection, season_id: int, name: str, start_md: str,
                  end_md: str, percent: int) -> None:
    """Save changed season values."""
    conn.execute("UPDATE seasons SET name = ?, start_md = ?, end_md = ?, percent_change = ? "
                 "WHERE id = ?", (name, start_md, end_md, percent, season_id))


def set_season_active(conn: sqlite3.Connection, season_id: int, is_active: bool) -> None:
    """Switch a season on or off."""
    conn.execute("UPDATE seasons SET is_active = ? WHERE id = ?",
                 (1 if is_active else 0, season_id))
