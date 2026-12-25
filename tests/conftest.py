"""Shared test tools. Tests never touch the real database file."""
import pytest

from app.database.connection import get_connection
from app.database.schema import create_tables
from app.database.seed import seed_users
from app.models.user import User
from app.repositories import user_repository
from app.services import account_service
from app.utils import clock, security


@pytest.fixture(autouse=True)
def fast_password_hashing(monkeypatch):
    """Use a cheap hash cost in tests so they run fast (the real app uses the full cost)."""
    monkeypatch.setattr(security, "_ITERATIONS", 1000)


@pytest.fixture
def db():
    """An empty in-memory database with all tables."""
    conn = get_connection(":memory:")
    create_tables(conn)
    yield conn
    conn.close()


@pytest.fixture
def fake_clock():
    """Call fake_clock(datetime(...)) to set 'now'. The real clock returns after the test."""
    yield clock.set_fake_now
    clock.clear_fake_now()


@pytest.fixture
def guest_user(db):
    """A signed-up guest (username ravi_k, password Guest12345, phone 9876543210)."""
    return account_service.sign_up(db, "Ravi Kumar", "9876543210", "ravi@example.com",
                                   "ravi_k", "Guest12345")


@pytest.fixture
def other_guest_user(db):
    """A second signed-up guest."""
    return account_service.sign_up(db, "Asha Patel", "9123456780", "asha@example.com",
                                   "asha_p", "Guest12345")


@pytest.fixture
def staff_db(db, staff_env):
    """The empty database plus the admin and receptionist users."""
    seed_users.seed(db)
    return db


@pytest.fixture
def admin_user(staff_db):
    """The seeded Admin (username admin, password AdminPass123)."""
    return User.from_row(user_repository.find_by_username(staff_db, "admin"))


@pytest.fixture
def receptionist_user(staff_db):
    """The seeded Receptionist (username reception, password DeskPass123)."""
    return User.from_row(user_repository.find_by_username(staff_db, "reception"))


@pytest.fixture
def staff_env(monkeypatch):
    """Staff login values for the seed, so tests do not read the real .env."""
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "AdminPass123")
    monkeypatch.setenv("RECEPTIONIST_USERNAME", "reception")
    monkeypatch.setenv("RECEPTIONIST_PASSWORD", "DeskPass123")


@pytest.fixture
def booking_db(staff_db, fake_clock):
    """Settings, 28 hotels, admin + receptionist, and 'now' = 2026-03-01 (a Sunday).
    Hotel 1 has rooms 1-2 Standard (Rs. 3000), 3-4 Deluxe, 5-6 Premium, 7-8 Suite."""
    from datetime import datetime
    from app.database.seed import seed_hotels, seed_settings
    seed_settings.seed(staff_db)
    seed_hotels.seed(staff_db)
    fake_clock(datetime(2026, 3, 1, 10, 0, 0))
    return staff_db
