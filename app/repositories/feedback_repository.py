"""SQL for guest feedback and the rating numbers used by the suggestion."""
import sqlite3

from app.repositories.booking_repository import BOOKING_SELECT


def add_feedback(conn: sqlite3.Connection, booking_id: int, overall: int, cleanliness: int,
                 comment: str | None, created_at: str) -> int:
    """Save feedback for a booking and return its id."""
    cursor = conn.execute(
        "INSERT INTO feedback (booking_id, overall, cleanliness, comment, created_at) "
        "VALUES (?, ?, ?, ?, ?)", (booking_id, overall, cleanliness, comment, created_at))
    return cursor.lastrowid


def find_by_booking(conn: sqlite3.Connection, booking_id: int) -> sqlite3.Row | None:
    """The feedback of a booking, or None."""
    return conn.execute("SELECT * FROM feedback WHERE booking_id = ?", (booking_id,)).fetchone()


def count_all(conn: sqlite3.Connection) -> int:
    """How many feedback entries exist."""
    return conn.execute("SELECT COUNT(*) FROM feedback").fetchone()[0]


def list_waiting_by_guest(conn: sqlite3.Connection, guest_id: int) -> list[sqlite3.Row]:
    """A guest's finished stays that have no feedback yet, newest first."""
    return conn.execute(
        BOOKING_SELECT + "WHERE b.guest_id = ? AND b.status = 'CHECKED_OUT' "
        "AND NOT EXISTS (SELECT 1 FROM feedback f WHERE f.booking_id = b.id) "
        "ORDER BY b.id DESC", (guest_id,)).fetchall()


def list_hotel_rating_rows(conn: sqlite3.Connection, city_id: int) -> list[sqlite3.Row]:
    """Every active hotel of a city: review count, averages and lowest room price."""
    return conn.execute(
        """SELECT h.id AS hotel_id, h.name AS name,
                  COUNT(f.id) AS review_count,
                  AVG(f.overall) AS average_overall,
                  AVG(f.cleanliness) AS average_cleanliness,
                  COALESCE((SELECT MIN(t.base_price_paise) FROM room_types t
                             WHERE t.hotel_id = h.id AND t.is_active = 1), 0) AS lowest_price_paise
             FROM hotels h
             LEFT JOIN rooms r ON r.hotel_id = h.id
             LEFT JOIN bookings b ON b.room_id = r.id
             LEFT JOIN feedback f ON f.booking_id = b.id
            WHERE h.city_id = ? AND h.is_active = 1
            GROUP BY h.id, h.name
            ORDER BY h.name""", (city_id,)).fetchall()


def list_recent_comments(conn: sqlite3.Connection, hotel_id: int, limit: int) -> list[str]:
    """The newest non-empty comments of a hotel."""
    rows = conn.execute(
        """SELECT f.comment FROM feedback f
             JOIN bookings b ON b.id = f.booking_id
             JOIN rooms r ON r.id = b.room_id
            WHERE r.hotel_id = ? AND f.comment IS NOT NULL AND f.comment <> ''
            ORDER BY f.id DESC LIMIT ?""", (hotel_id, limit)).fetchall()
    return [row[0] for row in rows]
