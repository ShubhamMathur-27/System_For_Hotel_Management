"""SQL for cities and hotels."""
import sqlite3


def add_city(conn: sqlite3.Connection, name: str) -> int:
    """Add a city and return its id."""
    cursor = conn.execute("INSERT INTO cities (name) VALUES (?)", (name,))
    return cursor.lastrowid


def add_hotel(conn: sqlite3.Connection, city_id: int, name: str) -> int:
    """Add a hotel to a city and return its id."""
    cursor = conn.execute("INSERT INTO hotels (city_id, name) VALUES (?, ?)", (city_id, name))
    return cursor.lastrowid


def count_cities(conn: sqlite3.Connection) -> int:
    """How many cities exist."""
    return conn.execute("SELECT COUNT(*) FROM cities").fetchone()[0]


def count_hotels(conn: sqlite3.Connection) -> int:
    """How many hotels exist."""
    return conn.execute("SELECT COUNT(*) FROM hotels").fetchone()[0]


def list_cities(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """All cities, in name order."""
    return conn.execute("SELECT id, name FROM cities ORDER BY name").fetchall()


def find_city(conn: sqlite3.Connection, city_id: int) -> sqlite3.Row | None:
    """One city, or None."""
    return conn.execute("SELECT id, name FROM cities WHERE id = ?", (city_id,)).fetchone()


def find_active_hotel(conn: sqlite3.Connection, hotel_id: int) -> sqlite3.Row | None:
    """One active hotel, or None (inactive hotels are hidden)."""
    return conn.execute(
        "SELECT id, city_id, name FROM hotels WHERE id = ? AND is_active = 1", (hotel_id,)
    ).fetchone()


def list_hotel_summaries(conn: sqlite3.Connection, city_id: int) -> list[sqlite3.Row]:
    """Active hotels of a city with average overall rating, review count and lowest price."""
    return conn.execute(
        """SELECT h.id, h.name,
                  r.average_rating AS average_rating,
                  COALESCE(r.review_count, 0) AS review_count,
                  (SELECT MIN(t.base_price_paise) FROM room_types t
                    WHERE t.hotel_id = h.id AND t.is_active = 1) AS lowest_price_paise
             FROM hotels h
             LEFT JOIN (SELECT rooms.hotel_id AS hotel_id,
                               AVG(feedback.overall) AS average_rating,
                               COUNT(*) AS review_count
                          FROM feedback
                          JOIN bookings ON bookings.id = feedback.booking_id
                          JOIN rooms ON rooms.id = bookings.room_id
                         GROUP BY rooms.hotel_id) r ON r.hotel_id = h.id
            WHERE h.city_id = ? AND h.is_active = 1
            ORDER BY h.name""",
        (city_id,),
    ).fetchall()


def find_hotel(conn: sqlite3.Connection, hotel_id: int) -> sqlite3.Row | None:
    """One hotel, active or not, or None."""
    return conn.execute(
        "SELECT id, city_id, name, is_active FROM hotels WHERE id = ?", (hotel_id,)).fetchone()


def list_all_hotels(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Every hotel (also switched off ones) with its city name, for the Admin."""
    return conn.execute(
        "SELECT h.id, h.name, c.name AS city_name, h.is_active FROM hotels h "
        "JOIN cities c ON c.id = h.city_id ORDER BY c.name, h.name").fetchall()


def name_is_taken(conn: sqlite3.Connection, name: str, except_hotel_id: int = 0) -> bool:
    """True if another hotel has this name (capital letters do not matter)."""
    row = conn.execute(
        "SELECT 1 FROM hotels WHERE LOWER(name) = LOWER(?) AND id != ?",
        (name, except_hotel_id)).fetchone()
    return row is not None


def rename_hotel(conn: sqlite3.Connection, hotel_id: int, name: str) -> None:
    """Save a new hotel name."""
    conn.execute("UPDATE hotels SET name = ? WHERE id = ?", (name, hotel_id))


def set_hotel_active(conn: sqlite3.Connection, hotel_id: int, is_active: bool) -> None:
    """Switch a hotel on or off (hotels are never deleted)."""
    conn.execute("UPDATE hotels SET is_active = ? WHERE id = ?", (1 if is_active else 0, hotel_id))
