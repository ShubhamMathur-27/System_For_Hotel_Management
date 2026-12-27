"""SQL for guests, guest notes and a guest's stays."""
import sqlite3


def add_guest(conn: sqlite3.Connection, name: str, phone: str, email: str | None,
              created_at: str) -> int:
    """Add a guest and return the id."""
    cursor = conn.execute(
        "INSERT INTO guests (name, phone, email, created_at) VALUES (?, ?, ?, ?)",
        (name, phone, email, created_at),
    )
    return cursor.lastrowid


def find_by_id(conn: sqlite3.Connection, guest_id: int) -> sqlite3.Row | None:
    """Return the guest row, or None."""
    return conn.execute("SELECT * FROM guests WHERE id = ?", (guest_id,)).fetchone()


def find_by_phone(conn: sqlite3.Connection, phone: str) -> sqlite3.Row | None:
    """Return the guest with exactly this phone, or None."""
    return conn.execute("SELECT * FROM guests WHERE phone = ?", (phone,)).fetchone()


def update_guest(conn: sqlite3.Connection, guest_id: int, name: str, phone: str,
                 email: str | None) -> None:
    """Change the name, phone and email of a guest."""
    conn.execute(
        "UPDATE guests SET name = ?, phone = ?, email = ? WHERE id = ?",
        (name, phone, email, guest_id),
    )


def search_guests(conn: sqlite3.Connection, text: str, limit: int) -> list[sqlite3.Row]:
    """Guests whose name or phone contains the text (any letter case), sorted by name.
    instr() is used instead of LIKE so that % and _ are just normal characters."""
    return conn.execute(
        "SELECT * FROM guests WHERE instr(lower(name), lower(?)) > 0 OR instr(phone, ?) > 0 "
        "ORDER BY name, id LIMIT ?", (text, text, limit)).fetchall()


def add_note(conn: sqlite3.Connection, guest_id: int, note: str, created_by: int,
             created_at: str) -> int:
    """Save a note about a guest and return its id."""
    cursor = conn.execute(
        "INSERT INTO guest_notes (guest_id, note, created_by, created_at) VALUES (?, ?, ?, ?)",
        (guest_id, note, created_by, created_at))
    return cursor.lastrowid


def list_notes(conn: sqlite3.Connection, guest_id: int) -> list[sqlite3.Row]:
    """Notes of a guest, newest first, with the username of the writer."""
    return conn.execute(
        "SELECT n.id, n.note, n.created_at, u.username AS written_by "
        "FROM guest_notes n JOIN users u ON u.id = n.created_by "
        "WHERE n.guest_id = ? ORDER BY n.created_at DESC, n.id DESC", (guest_id,)).fetchall()


def list_stays(conn: sqlite3.Connection, guest_id: int) -> list[sqlite3.Row]:
    """All bookings of a guest, newest check-in first, with hotel name and room number."""
    return conn.execute(
        "SELECT b.booking_number, h.name AS hotel_name, r.room_number, b.check_in_date, "
        "b.check_out_date, b.status, b.final_bill_paise "
        "FROM bookings b JOIN rooms r ON r.id = b.room_id JOIN hotels h ON h.id = r.hotel_id "
        "WHERE b.guest_id = ? ORDER BY b.check_in_date DESC, b.id DESC", (guest_id,)).fetchall()


def total_spent_paise(conn: sqlite3.Connection, guest_id: int) -> int:
    """Sum of the final bills of the guest's completed stays."""
    return conn.execute(
        "SELECT COALESCE(SUM(final_bill_paise), 0) FROM bookings "
        "WHERE guest_id = ? AND status = 'CHECKED_OUT'", (guest_id,)).fetchone()[0]


def set_loyalty_points(conn: sqlite3.Connection, guest_id: int, points: int) -> None:
    """Save the guest's loyalty points balance."""
    conn.execute("UPDATE guests SET loyalty_points = ? WHERE id = ?", (points, guest_id))
