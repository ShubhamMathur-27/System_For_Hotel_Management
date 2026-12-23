import sqlite3

import pytest

from app.database.connection import get_connection, transaction
from app.database.schema import create_tables

EXPECTED_TABLES = {
    "settings", "cities", "hotels", "room_types", "rooms", "guests", "users", "guest_notes",
    "seasons", "services", "discount_codes", "bookings", "booking_services", "feedback",
    "audit_log", "schema_info",
}


def table_names(conn):
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {row["name"] for row in rows}


def test_all_16_tables_exist(db):
    assert EXPECTED_TABLES <= table_names(db)


def test_create_tables_twice_is_safe(db):
    create_tables(db)
    assert db.execute("SELECT COUNT(*) FROM schema_info").fetchone()[0] == 1


def test_foreign_keys_are_on(db):
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_transaction_commits_on_success(db):
    with transaction(db):
        db.execute("INSERT INTO cities (name) VALUES (?)", ("Delhi",))
    assert db.execute("SELECT COUNT(*) FROM cities").fetchone()[0] == 1


def test_transaction_rolls_back_on_error(db):
    with pytest.raises(RuntimeError):
        with transaction(db):
            db.execute("INSERT INTO cities (name) VALUES (?)", ("Delhi",))
            db.execute("INSERT INTO cities (name) VALUES (?)", ("Mumbai",))
            raise RuntimeError("fail halfway")
    assert db.execute("SELECT COUNT(*) FROM cities").fetchone()[0] == 0


def test_nested_transaction_joins_outer_one(db):
    with pytest.raises(RuntimeError):
        with transaction(db):
            with transaction(db):
                db.execute("INSERT INTO cities (name) VALUES (?)", ("Delhi",))
            raise RuntimeError("outer fails")
    assert db.execute("SELECT COUNT(*) FROM cities").fetchone()[0] == 0


def make_hotel_room(db):
    db.execute("INSERT INTO cities (name) VALUES ('Delhi')")
    db.execute("INSERT INTO hotels (city_id, name) VALUES (1, 'H1')")
    db.execute("INSERT INTO room_types (hotel_id, name, base_price_paise) VALUES (1, 'Std', 100000)")


def test_bad_room_status_rejected(db):
    make_hotel_room(db)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO rooms (hotel_id, room_type_id, room_number, floor, status) "
                   "VALUES (1, 1, '101', 1, 'Broken')")


def test_duplicate_phone_rejected(db):
    db.execute("INSERT INTO guests (name, phone, created_at) VALUES ('A', '9876543210', 'now')")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO guests (name, phone, created_at) VALUES ('B', '9876543210', 'now')")


def test_rating_six_rejected(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO feedback (booking_id, overall, cleanliness, created_at) "
                   "VALUES (1, 6, 5, 'now')")


def test_foreign_key_is_enforced(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO hotels (city_id, name) VALUES (999, 'Ghost')")


def test_price_must_be_positive(db):
    make_hotel_room(db)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO room_types (hotel_id, name, base_price_paise) VALUES (1, 'Free', 0)")


def test_username_is_unique_ignoring_case(db):
    sql = ("INSERT INTO users (username, password_hash, salt, role, created_at) "
           "VALUES (?, 'h', 's', 'GUEST', 'now')")
    db.execute(sql, ("Ravi",))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(sql, ("RAVI",))


def test_file_database_is_created_in_new_folder(tmp_path):
    path = tmp_path / "new_folder" / "test.db"
    conn = get_connection(path)
    create_tables(conn)
    conn.close()
    assert path.exists()


def test_zero_byte_database_file_works(tmp_path):
    path = tmp_path / "empty.db"
    path.write_bytes(b"")
    conn = get_connection(path)
    create_tables(conn)
    assert "bookings" in table_names(conn)
    conn.close()
