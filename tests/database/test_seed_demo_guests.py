from app.database.seed import seed_demo_guests
from app.database.seed.seed_runner import seed_if_needed
from app.repositories import guest_repository
from app.utils.validators import validate_name, validate_phone, validate_email


def count(db, table):
    return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_about_forty_valid_unique_guests_without_login(db):
    seed_demo_guests.seed(db)
    assert count(db, "guests") == 40
    assert count(db, "users") == 0
    for row in db.execute("SELECT * FROM guests").fetchall():
        validate_name(row["name"]), validate_phone(row["phone"]), validate_email(row["email"])


def test_running_twice_does_not_double(db):
    seed_demo_guests.seed(db)
    seed_demo_guests.seed(db)
    assert count(db, "guests") == 40


def test_existing_phone_is_skipped_not_crashed(db):
    guest_repository.add_guest(db, "Real Person", "9000010001", "r@example.com", "2026-01-01 10:00:00")
    seed_demo_guests.seed(db)
    assert count(db, "guests") == 40


def test_first_start_creates_demo_guests_and_second_start_does_not_double(db, staff_env):
    seed_if_needed(db)
    seed_if_needed(db)
    assert count(db, "guests") == 40


def test_old_database_without_demo_guests_gets_them(db, staff_env):
    seed_if_needed(db)
    db.execute("DELETE FROM feedback")
    db.execute("DELETE FROM bookings")
    db.execute("DELETE FROM guests")
    seed_if_needed(db)
    assert count(db, "guests") == 40
