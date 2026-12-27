"""SQL for room types and rooms."""
import sqlite3


def add_room_type(conn: sqlite3.Connection, hotel_id: int, name: str, base_price_paise: int) -> int:
    """Add a room type with its base price per night and return its id."""
    cursor = conn.execute(
        "INSERT INTO room_types (hotel_id, name, base_price_paise) VALUES (?, ?, ?)",
        (hotel_id, name, base_price_paise),
    )
    return cursor.lastrowid


def add_room(conn: sqlite3.Connection, hotel_id: int, room_type_id: int,
             room_number: str, floor: int) -> int:
    """Add a room (status Available) and return its id."""
    cursor = conn.execute(
        "INSERT INTO rooms (hotel_id, room_type_id, room_number, floor) VALUES (?, ?, ?, ?)",
        (hotel_id, room_type_id, room_number, floor),
    )
    return cursor.lastrowid


def count_room_types(conn: sqlite3.Connection) -> int:
    """How many room types exist."""
    return conn.execute("SELECT COUNT(*) FROM room_types").fetchone()[0]


def count_rooms(conn: sqlite3.Connection) -> int:
    """How many rooms exist."""
    return conn.execute("SELECT COUNT(*) FROM rooms").fetchone()[0]


def list_room_type_names(conn: sqlite3.Connection, hotel_id: int) -> list[str]:
    """Names of the active room types of a hotel, cheapest first."""
    rows = conn.execute(
        "SELECT name FROM room_types WHERE hotel_id = ? AND is_active = 1 "
        "ORDER BY base_price_paise, name", (hotel_id,)).fetchall()
    return [row["name"] for row in rows]


def search_rooms(conn: sqlite3.Connection, hotel_id: int, room_type: str | None,
                 min_price_paise: int | None, max_price_paise: int | None,
                 floor: int | None, descending: bool) -> list[sqlite3.Row]:
    """Rooms of a hotel. Each filter is skipped when it is None. Sorted by price."""
    sql = ("SELECT r.id, r.room_number, t.name AS room_type, r.floor, "
           "t.base_price_paise AS price_paise, r.status "
           "FROM rooms r JOIN room_types t ON t.id = r.room_type_id "
           "WHERE r.hotel_id = ?")
    values: list = [hotel_id]
    if room_type is not None:
        sql += " AND t.name = ?"
        values.append(room_type)
    if min_price_paise is not None:
        sql += " AND t.base_price_paise >= ?"
        values.append(min_price_paise)
    if max_price_paise is not None:
        sql += " AND t.base_price_paise <= ?"
        values.append(max_price_paise)
    if floor is not None:
        sql += " AND r.floor = ?"
        values.append(floor)
    sql += " ORDER BY t.base_price_paise " + ("DESC" if descending else "ASC") + ", r.room_number"
    return conn.execute(sql, values).fetchall()


def find_room(conn: sqlite3.Connection, room_id: int) -> sqlite3.Row | None:
    """One room with its hotel, status, price per night and whether its hotel is active."""
    return conn.execute(
        "SELECT r.id, r.hotel_id, r.room_number, r.status, t.base_price_paise AS price_paise, "
        "h.is_active AS hotel_is_active "
        "FROM rooms r JOIN room_types t ON t.id = r.room_type_id JOIN hotels h ON h.id = r.hotel_id "
        "WHERE r.id = ?", (room_id,)).fetchone()


def set_status(conn: sqlite3.Connection, room_id: int, status: str) -> None:
    """Change the status of a room (Available, Occupied, Needs Cleaning, Under Maintenance)."""
    conn.execute("UPDATE rooms SET status = ? WHERE id = ?", (status, room_id))


def list_rooms_with_status(conn: sqlite3.Connection, hotel_id: int, status: str) -> list[sqlite3.Row]:
    """Rooms of a hotel that have this status."""
    return conn.execute(
        "SELECT r.id, r.room_number, t.name AS room_type, r.floor, t.base_price_paise AS price_paise, r.status "
        "FROM rooms r JOIN room_types t ON t.id = r.room_type_id "
        "WHERE r.hotel_id = ? AND r.status = ? ORDER BY r.room_number", (hotel_id, status)).fetchall()


def first_room_id(conn: sqlite3.Connection, hotel_id: int) -> int | None:
    """The lowest room id of a hotel, or None."""
    row = conn.execute("SELECT MIN(id) FROM rooms WHERE hotel_id = ?", (hotel_id,)).fetchone()
    return row[0]


def list_room_types(conn: sqlite3.Connection, hotel_id: int) -> list[sqlite3.Row]:
    """All room types of a hotel (also switched off ones), cheapest first."""
    return conn.execute(
        "SELECT id, hotel_id, name, base_price_paise, is_active FROM room_types "
        "WHERE hotel_id = ? ORDER BY base_price_paise, name", (hotel_id,)).fetchall()


def find_room_type(conn: sqlite3.Connection, room_type_id: int) -> sqlite3.Row | None:
    """One room type, or None."""
    return conn.execute(
        "SELECT id, hotel_id, name, base_price_paise, is_active FROM room_types WHERE id = ?",
        (room_type_id,)).fetchone()


def room_type_name_taken(conn: sqlite3.Connection, hotel_id: int, name: str) -> bool:
    """True if the hotel already has a room type with this name (capital letters do not matter)."""
    row = conn.execute(
        "SELECT 1 FROM room_types WHERE hotel_id = ? AND LOWER(name) = LOWER(?)",
        (hotel_id, name)).fetchone()
    return row is not None


def update_room_type_price(conn: sqlite3.Connection, room_type_id: int, price_paise: int) -> None:
    """Save a new base price per night."""
    conn.execute("UPDATE room_types SET base_price_paise = ? WHERE id = ?",
                 (price_paise, room_type_id))


def list_rooms_of_hotel(conn: sqlite3.Connection, hotel_id: int) -> list[sqlite3.Row]:
    """All rooms of a hotel with type name and status."""
    return conn.execute(
        "SELECT r.id, r.hotel_id, r.room_number, r.floor, r.status, t.name AS room_type "
        "FROM rooms r JOIN room_types t ON t.id = r.room_type_id "
        "WHERE r.hotel_id = ? ORDER BY r.room_number", (hotel_id,)).fetchall()


def find_room_row(conn: sqlite3.Connection, room_id: int) -> sqlite3.Row | None:
    """One room (id, hotel_id, number, floor, status), or None."""
    return conn.execute(
        "SELECT id, hotel_id, room_type_id, room_number, floor, status FROM rooms WHERE id = ?",
        (room_id,)).fetchone()


def room_number_taken(conn: sqlite3.Connection, hotel_id: int, room_number: str,
                      except_room_id: int = 0) -> bool:
    """True if another room of the hotel has this number (capital letters do not matter)."""
    row = conn.execute(
        "SELECT 1 FROM rooms WHERE hotel_id = ? AND LOWER(room_number) = LOWER(?) AND id != ?",
        (hotel_id, room_number, except_room_id)).fetchone()
    return row is not None


def update_room(conn: sqlite3.Connection, room_id: int, room_number: str, floor: int) -> None:
    """Save a new room number and floor."""
    conn.execute("UPDATE rooms SET room_number = ?, floor = ? WHERE id = ?",
                 (room_number, floor, room_id))
