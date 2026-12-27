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


def list_active_services(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Services that can be added to a stay."""
    return conn.execute("SELECT * FROM services WHERE is_active = 1 ORDER BY id").fetchall()


def find_service(conn: sqlite3.Connection, service_id: int) -> sqlite3.Row | None:
    """One service, or None."""
    return conn.execute("SELECT * FROM services WHERE id = ?", (service_id,)).fetchone()


def add_booking_service(conn: sqlite3.Connection, line) -> int:
    """Save a service line of a stay. `line` is a NewServiceLine."""
    cursor = conn.execute(
        "INSERT INTO booking_services (booking_id, service_id, quantity, unit_price_paise, added_on, added_by) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (line.booking_id, line.service_id, line.quantity, line.unit_price_paise, line.added_on, line.added_by))
    return cursor.lastrowid


def services_total_paise(conn: sqlite3.Connection, booking_id: int) -> int:
    """Sum of quantity x saved price of all service lines of a stay."""
    return conn.execute(
        "SELECT COALESCE(SUM(quantity * unit_price_paise), 0) FROM booking_services WHERE booking_id = ?",
        (booking_id,)).fetchone()[0]


def list_booking_services(conn: sqlite3.Connection, booking_id: int) -> list[sqlite3.Row]:
    """The service lines of a stay with the service names."""
    return conn.execute(
        "SELECT s.name, l.quantity, l.unit_price_paise FROM booking_services l "
        "JOIN services s ON s.id = l.service_id WHERE l.booking_id = ? ORDER BY l.id", (booking_id,)).fetchall()


def service_name_taken(conn: sqlite3.Connection, name: str) -> bool:
    """True if a service has this name (capital letters do not matter)."""
    row = conn.execute("SELECT 1 FROM services WHERE LOWER(name) = LOWER(?)", (name,)).fetchone()
    return row is not None


def update_service_price(conn: sqlite3.Connection, service_id: int, price_paise: int) -> None:
    """Save a new service price (saved stay lines keep their own price)."""
    conn.execute("UPDATE services SET price_paise = ? WHERE id = ?", (price_paise, service_id))


def set_service_active(conn: sqlite3.Connection, service_id: int, is_active: bool) -> None:
    """Switch a service on or off."""
    conn.execute("UPDATE services SET is_active = ? WHERE id = ?",
                 (1 if is_active else 0, service_id))
