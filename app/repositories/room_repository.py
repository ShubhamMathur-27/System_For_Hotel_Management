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
