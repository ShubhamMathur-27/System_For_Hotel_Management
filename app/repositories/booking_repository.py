"""SQL for the bookings table (phase 5: create, find, list, cancel)."""
import sqlite3

from app.models.booking import NewBooking

BOOKING_SELECT = (
    "SELECT b.id, b.booking_number, b.guest_id, b.room_id, r.hotel_id, g.name AS guest_name, "
    "g.phone AS guest_phone, "
    "h.name AS hotel_name, r.room_number, t.name AS room_type, b.check_in_date, b.check_out_date, "
    "b.nights, b.status, b.room_charge_paise, b.advance_paise, b.payment_method, "
    "b.payment_reference, b.refund_paise "
    "FROM bookings b JOIN guests g ON g.id = b.guest_id JOIN rooms r ON r.id = b.room_id "
    "JOIN room_types t ON t.id = r.room_type_id JOIN hotels h ON h.id = r.hotel_id "
)
SEARCH_LIMIT = 50


def find_free_rooms(conn: sqlite3.Connection, hotel_id: int,
                    check_in: str, check_out: str) -> list[sqlite3.Row]:
    """Rooms of a hotel that are not under maintenance and have no booking sharing a night."""
    return conn.execute(
        "SELECT r.id, r.room_number, t.name AS room_type, r.floor, "
        "t.base_price_paise AS price_paise, r.status "
        "FROM rooms r JOIN room_types t ON t.id = r.room_type_id "
        "WHERE r.hotel_id = ? AND r.status != 'Under Maintenance' AND NOT EXISTS ("
        "  SELECT 1 FROM bookings b WHERE b.room_id = r.id AND b.status != 'CANCELLED' "
        "  AND ? < b.check_out_date AND ? > b.check_in_date) "
        "ORDER BY t.base_price_paise, r.room_number", (hotel_id, check_in, check_out)).fetchall()


def list_active_stays(conn: sqlite3.Connection, room_id: int) -> list[sqlite3.Row]:
    """Check-in and check-out dates of the room's bookings that are not cancelled."""
    return conn.execute(
        "SELECT check_in_date, check_out_date FROM bookings "
        "WHERE room_id = ? AND status != 'CANCELLED'",
        (room_id,)).fetchall()


def add_booking(conn: sqlite3.Connection, new: NewBooking) -> int:
    """Save a new BOOKED booking with its number (BK000001...) and return its id."""
    cursor = conn.execute(
        "INSERT INTO bookings (guest_id, room_id, check_in_date, check_out_date, nights, status, "
        "subtotal_paise, long_stay_discount_paise, room_charge_paise, advance_paise, "
        "payment_method, payment_reference, created_by, created_at) "
        "VALUES (?, ?, ?, ?, ?, 'BOOKED', ?, ?, ?, ?, ?, ?, ?, ?)",
        (new.guest_id, new.room_id, new.check_in_date, new.check_out_date, new.nights,
         new.subtotal_paise, new.long_stay_discount_paise, new.room_charge_paise, new.advance_paise,
         new.payment_method, new.payment_reference, new.created_by, new.created_at))
    booking_id = cursor.lastrowid
    number = f"BK{booking_id:06d}"
    conn.execute("UPDATE bookings SET booking_number = ? WHERE id = ?", (number, booking_id))
    return booking_id


def find_by_id(conn: sqlite3.Connection, booking_id: int) -> sqlite3.Row | None:
    """One booking with names, or None."""
    return conn.execute(BOOKING_SELECT + "WHERE b.id = ?", (booking_id,)).fetchone()


def list_by_guest(conn: sqlite3.Connection, guest_id: int) -> list[sqlite3.Row]:
    """All bookings of a guest, newest first."""
    return conn.execute(BOOKING_SELECT + "WHERE b.guest_id = ? ORDER BY b.id DESC",
                        (guest_id,)).fetchall()


def search_by_number(conn: sqlite3.Connection, booking_number: str) -> list[sqlite3.Row]:
    """The booking with exactly this number (as a list of 0 or 1)."""
    return conn.execute(BOOKING_SELECT + "WHERE b.booking_number = ?", (booking_number,)).fetchall()


def search_by_guest_text(conn: sqlite3.Connection, text: str) -> list[sqlite3.Row]:
    """Bookings of guests whose name or phone contains the text. instr() keeps % and _ harmless."""
    return conn.execute(
        BOOKING_SELECT + "WHERE instr(lower(g.name), lower(?)) > 0 OR instr(g.phone, ?) > 0 "
        "ORDER BY b.id DESC LIMIT ?", (text, text, SEARCH_LIMIT)).fetchall()


def search_by_night(conn: sqlite3.Connection, date_text: str) -> list[sqlite3.Row]:
    """Bookings that include this night (check-in day up to the day before check-out)."""
    return conn.execute(
        BOOKING_SELECT + "WHERE b.check_in_date <= ? AND ? < b.check_out_date "
        "ORDER BY b.id DESC LIMIT ?", (date_text, date_text, SEARCH_LIMIT)).fetchall()


def mark_cancelled(conn: sqlite3.Connection, booking_id: int,
                   cancelled_at: str, refund_paise: int) -> None:
    """Set a BOOKED booking to CANCELLED with its refund."""
    conn.execute(
        "UPDATE bookings SET status = 'CANCELLED', cancelled_at = ?, refund_paise = ? "
        "WHERE id = ? AND status = 'BOOKED'", (cancelled_at, refund_paise, booking_id))


# ---------- stay and bill (phase 6) ----------

def list_other_active_stays(conn: sqlite3.Connection, room_id: int, booking_id: int) -> list[sqlite3.Row]:
    """Dates of the room's other bookings that are not cancelled."""
    return conn.execute(
        "SELECT check_in_date, check_out_date FROM bookings "
        "WHERE room_id = ? AND id != ? AND status != 'CANCELLED'", (room_id, booking_id)).fetchall()


def set_checked_in(conn: sqlite3.Connection, booking_id: int, checked_in_at: str) -> None:
    """BOOKED -> CHECKED_IN."""
    conn.execute(
        "UPDATE bookings SET status = 'CHECKED_IN', checked_in_at = ? WHERE id = ? AND status = 'BOOKED'",
        (checked_in_at, booking_id))


def update_stay_dates(conn: sqlite3.Connection, booking_id: int, check_out: str, nights: int,
                      subtotal_paise: int, discount_paise: int, room_charge_paise: int) -> None:
    """Save a longer stay with its new price."""
    conn.execute(
        "UPDATE bookings SET check_out_date = ?, nights = ?, subtotal_paise = ?, "
        "long_stay_discount_paise = ?, room_charge_paise = ? WHERE id = ?",
        (check_out, nights, subtotal_paise, discount_paise, room_charge_paise, booking_id))


def list_arrivals(conn: sqlite3.Connection, hotel_id: int, today: str) -> list[sqlite3.Row]:
    """BOOKED bookings of the hotel whose check-in date is today."""
    return conn.execute(
        BOOKING_SELECT + "WHERE r.hotel_id = ? AND b.status = 'BOOKED' AND b.check_in_date = ? "
        "ORDER BY b.id", (hotel_id, today)).fetchall()


def list_departures(conn: sqlite3.Connection, hotel_id: int, today: str) -> list[sqlite3.Row]:
    """CHECKED_IN bookings of the hotel that should leave today or are overdue."""
    return conn.execute(
        BOOKING_SELECT + "WHERE r.hotel_id = ? AND b.status = 'CHECKED_IN' AND b.check_out_date <= ? "
        "ORDER BY b.id", (hotel_id, today)).fetchall()


def list_checked_out_by_guest(conn: sqlite3.Connection, guest_id: int) -> list[sqlite3.Row]:
    """A guest's finished stays (they have an invoice), newest first."""
    return conn.execute(
        BOOKING_SELECT + "WHERE b.guest_id = ? AND b.status = 'CHECKED_OUT' ORDER BY b.id DESC",
        (guest_id,)).fetchall()


def save_checkout(conn: sqlite3.Connection, booking_id: int, record) -> None:
    """Save the bill and set the booking to CHECKED_OUT. `record` is a CheckoutRecord."""
    bill = record.bill
    conn.execute(
        "UPDATE bookings SET status = 'CHECKED_OUT', checked_out_at = ?, services_total_paise = ?, "
        "late_charge_paise = ?, discount_code_id = ?, code_discount_paise = ?, points_used = ?, "
        "tax_paise = ?, final_bill_paise = ?, balance_paise = ?, balance_payment_method = ?, "
        "points_earned = ?, early_checkout_note = ? WHERE id = ? AND status = 'CHECKED_IN'",
        (record.checked_out_at, bill.services_total_paise, bill.late_charge_paise, record.discount_code_id,
         bill.code_discount_paise, bill.points_used, bill.tax_paise, bill.final_bill_paise,
         bill.balance_paise, record.balance_payment_method, bill.points_earned,
         record.early_checkout_note, booking_id))


def find_invoice_row(conn: sqlite3.Connection, booking_id: int) -> sqlite3.Row | None:
    """All stored bill fields of a booking, with the discount code text."""
    return conn.execute(
        "SELECT b.*, g.name AS guest_name, g.phone AS guest_phone, h.name AS hotel_name, "
        "r.room_number, t.name AS room_type, c.code AS discount_code "
        "FROM bookings b JOIN guests g ON g.id = b.guest_id JOIN rooms r ON r.id = b.room_id "
        "JOIN room_types t ON t.id = r.room_type_id JOIN hotels h ON h.id = r.hotel_id "
        "LEFT JOIN discount_codes c ON c.id = b.discount_code_id WHERE b.id = ?", (booking_id,)).fetchone()


def mark_checked_out_simple(conn: sqlite3.Connection, booking_id: int) -> None:
    """Demo data only: set a booking to CHECKED_OUT without a bill."""
    conn.execute("UPDATE bookings SET status = 'CHECKED_OUT' WHERE id = ?", (booking_id,))


def count_open_bookings_of_hotel(conn: sqlite3.Connection, hotel_id: int) -> int:
    """Bookings of a hotel that are BOOKED or CHECKED_IN (not finished yet)."""
    return conn.execute(
        "SELECT COUNT(*) FROM bookings b JOIN rooms r ON r.id = b.room_id "
        "WHERE r.hotel_id = ? AND b.status IN ('BOOKED', 'CHECKED_IN')", (hotel_id,)).fetchone()[0]


def count_future_bookings_of_room(conn: sqlite3.Connection, room_id: int, today: str) -> int:
    """BOOKED bookings of a room that have not started yet."""
    return conn.execute(
        "SELECT COUNT(*) FROM bookings WHERE room_id = ? AND status = 'BOOKED' "
        "AND check_in_date >= ?", (room_id, today)).fetchone()[0]
