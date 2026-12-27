"""CREATE TABLE statements for all 16 tables (see docs/06_DATABASE_DESIGN.md)."""
import re
import sqlite3

SCHEMA_VERSION = 1

_TABLES = [
    """CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL,
        updated_at TEXT)""",
    """CREATE TABLE IF NOT EXISTS cities (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE)""",
    """CREATE TABLE IF NOT EXISTS hotels (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        city_id INTEGER NOT NULL REFERENCES cities(id),
        name TEXT NOT NULL UNIQUE,
        is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)))""",
    """CREATE TABLE IF NOT EXISTS room_types (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        hotel_id INTEGER NOT NULL REFERENCES hotels(id),
        name TEXT NOT NULL,
        base_price_paise INTEGER NOT NULL CHECK (base_price_paise > 0),
        is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
        UNIQUE (hotel_id, name))""",
    """CREATE TABLE IF NOT EXISTS rooms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        hotel_id INTEGER NOT NULL REFERENCES hotels(id),
        room_type_id INTEGER NOT NULL REFERENCES room_types(id),
        room_number TEXT NOT NULL,
        floor INTEGER NOT NULL CHECK (floor BETWEEN 1 AND 20),
        status TEXT NOT NULL DEFAULT 'Available'
            CHECK (status IN ('Available', 'Occupied', 'Needs Cleaning', 'Under Maintenance')),
        UNIQUE (hotel_id, room_number))""",
    """CREATE TABLE IF NOT EXISTS guests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        phone TEXT NOT NULL UNIQUE,
        email TEXT,
        loyalty_points INTEGER NOT NULL DEFAULT 0 CHECK (loyalty_points >= 0),
        created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE COLLATE NOCASE,
        password_hash TEXT NOT NULL,
        salt TEXT NOT NULL,
        role TEXT NOT NULL CHECK (role IN ('GUEST', 'RECEPTIONIST', 'ADMIN')),
        is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
        guest_id INTEGER UNIQUE REFERENCES guests(id),
        created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS guest_notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        guest_id INTEGER NOT NULL REFERENCES guests(id),
        note TEXT NOT NULL,
        created_by INTEGER NOT NULL REFERENCES users(id),
        created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS seasons (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        start_md TEXT NOT NULL,
        end_md TEXT NOT NULL,
        percent_change INTEGER NOT NULL,
        is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)))""",
    """CREATE TABLE IF NOT EXISTS services (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        price_paise INTEGER NOT NULL CHECK (price_paise >= 0),
        is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)))""",
    """CREATE TABLE IF NOT EXISTS discount_codes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT NOT NULL UNIQUE,
        percent INTEGER NOT NULL CHECK (percent BETWEEN 1 AND 100),
        expiry_date TEXT NOT NULL,
        usage_limit INTEGER NOT NULL CHECK (usage_limit > 0),
        used_count INTEGER NOT NULL DEFAULT 0 CHECK (used_count >= 0),
        is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)))""",
    """CREATE TABLE IF NOT EXISTS bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        booking_number TEXT UNIQUE,
        guest_id INTEGER NOT NULL REFERENCES guests(id),
        room_id INTEGER NOT NULL REFERENCES rooms(id),
        check_in_date TEXT NOT NULL,
        check_out_date TEXT NOT NULL,
        nights INTEGER NOT NULL CHECK (nights > 0),
        status TEXT NOT NULL
            CHECK (status IN ('BOOKED', 'CHECKED_IN', 'CHECKED_OUT', 'CANCELLED')),
        subtotal_paise INTEGER NOT NULL,
        long_stay_discount_paise INTEGER NOT NULL DEFAULT 0,
        room_charge_paise INTEGER NOT NULL,
        advance_paise INTEGER NOT NULL CHECK (advance_paise > 0),
        payment_method TEXT NOT NULL CHECK (payment_method IN ('CASH', 'CARD', 'UPI')),
        payment_reference TEXT NOT NULL,
        created_by INTEGER REFERENCES users(id),
        created_at TEXT NOT NULL,
        cancelled_at TEXT,
        refund_paise INTEGER NOT NULL DEFAULT 0,
        checked_in_at TEXT,
        checked_out_at TEXT,
        services_total_paise INTEGER NOT NULL DEFAULT 0,
        late_charge_paise INTEGER NOT NULL DEFAULT 0,
        discount_code_id INTEGER REFERENCES discount_codes(id),
        code_discount_paise INTEGER NOT NULL DEFAULT 0,
        points_used INTEGER NOT NULL DEFAULT 0,
        tax_paise INTEGER NOT NULL DEFAULT 0,
        final_bill_paise INTEGER,
        balance_paise INTEGER,
        balance_payment_method TEXT CHECK (balance_payment_method IN ('CASH', 'CARD', 'UPI')),
        points_earned INTEGER NOT NULL DEFAULT 0,
        early_checkout_note TEXT,
        CHECK (check_out_date > check_in_date))""",
    """CREATE TABLE IF NOT EXISTS booking_services (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        booking_id INTEGER NOT NULL REFERENCES bookings(id),
        service_id INTEGER NOT NULL REFERENCES services(id),
        quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 20),
        unit_price_paise INTEGER NOT NULL CHECK (unit_price_paise >= 0),
        added_on TEXT NOT NULL,
        added_by INTEGER REFERENCES users(id))""",
    """CREATE TABLE IF NOT EXISTS feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        booking_id INTEGER NOT NULL UNIQUE REFERENCES bookings(id),
        overall INTEGER NOT NULL CHECK (overall BETWEEN 1 AND 5),
        cleanliness INTEGER NOT NULL CHECK (cleanliness BETWEEN 1 AND 5),
        comment TEXT,
        created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER REFERENCES users(id),
        username TEXT,
        action TEXT NOT NULL,
        details TEXT,
        created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS schema_info (
        version INTEGER NOT NULL)""",
]

_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_bookings_room_dates ON bookings (room_id, check_in_date, check_out_date)",
    "CREATE INDEX IF NOT EXISTS idx_bookings_guest ON bookings (guest_id)",
    "CREATE INDEX IF NOT EXISTS idx_bookings_status ON bookings (status)",
]


def create_tables(conn: sqlite3.Connection) -> None:
    """Create all tables and indexes if they do not exist yet. Safe to run many times."""
    for statement in _TABLES + _INDEXES:
        conn.execute(statement)
    has_version = conn.execute("SELECT 1 FROM schema_info").fetchone()
    if not has_version:
        conn.execute("INSERT INTO schema_info (version) VALUES (?)", (SCHEMA_VERSION,))


def table_names() -> list[str]:
    """The names of all our tables (used to check a backup file before restoring it)."""
    return [re.search(r"CREATE TABLE IF NOT EXISTS (\w+)", text).group(1) for text in _TABLES]
