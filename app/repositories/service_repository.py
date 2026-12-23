"""SQL for the services table (extra service functions are added in phase 6)."""
import sqlite3


def add_service(conn: sqlite3.Connection, name: str, price_paise: int) -> int:
    """Add a service and return its id."""
    cursor = conn.execute(
        "INSERT INTO services (name, price_paise) VALUES (?, ?)", (name, price_paise)
    )
    return cursor.lastrowid


def list_services(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Return all services."""
    return conn.execute("SELECT * FROM services ORDER BY id").fetchall()
