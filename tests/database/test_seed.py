import pytest

from app.database.database_setup import prepare_database
from app.database.seed.seed_runner import seed_if_needed
from app.errors import BusinessRuleError
from app.repositories import hotel_repository, room_repository, settings_repository, user_repository


def count(conn, table):
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_first_run_creates_everything(db, staff_env):
    assert seed_if_needed(db) is True
    assert hotel_repository.count_cities(db) == 7
    assert hotel_repository.count_hotels(db) == 28
    assert room_repository.count_room_types(db) == 112
    assert room_repository.count_rooms(db) == 224
    assert count(db, "services") == 6
    assert count(db, "seasons") == 2
    assert user_repository.count_users(db) == 2
    assert len(settings_repository.list_settings(db)) == 15


def test_four_hotels_in_every_city(db, staff_env):
    seed_if_needed(db)
    rows = db.execute("SELECT COUNT(*) AS n FROM hotels GROUP BY city_id").fetchall()
    assert [row["n"] for row in rows] == [4] * 7


def test_every_hotel_has_4_types_and_8_rooms(db, staff_env):
    seed_if_needed(db)
    assert {r[0] for r in db.execute("SELECT COUNT(*) FROM room_types GROUP BY hotel_id")} == {4}
    assert {r[0] for r in db.execute("SELECT COUNT(*) FROM rooms GROUP BY hotel_id")} == {8}


def test_hotels_have_different_prices(db, staff_env):
    seed_if_needed(db)
    prices = db.execute("SELECT base_price_paise FROM room_types WHERE name = 'Standard' "
                        "AND hotel_id IN (1, 2, 3, 4)").fetchall()
    assert len({row[0] for row in prices}) == 4


def test_running_seed_twice_adds_nothing(db, staff_env):
    seed_if_needed(db)
    assert seed_if_needed(db) is False
    assert hotel_repository.count_hotels(db) == 28
    assert user_repository.count_users(db) == 2


def test_passwords_are_not_stored_as_plain_text(db, staff_env):
    seed_if_needed(db)
    for row in db.execute("SELECT password_hash, salt FROM users"):
        assert "AdminPass123" not in row["password_hash"]
        assert "DeskPass123" not in row["password_hash"]
        assert len(row["salt"]) == 32


def test_staff_roles(db, staff_env):
    seed_if_needed(db)
    assert user_repository.find_by_username(db, "ADMIN")["role"] == "ADMIN"
    assert user_repository.find_by_username(db, "reception")["role"] == "RECEPTIONIST"


def test_missing_password_refuses_and_leaves_database_empty(db, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "")
    monkeypatch.setenv("RECEPTIONIST_PASSWORD", "DeskPass123")
    with pytest.raises(BusinessRuleError):
        seed_if_needed(db)
    assert hotel_repository.count_hotels(db) == 0
    assert count(db, "settings") == 0


def test_same_staff_usernames_refused(db, monkeypatch, staff_env):
    monkeypatch.setenv("RECEPTIONIST_USERNAME", "ADMIN")
    with pytest.raises(BusinessRuleError):
        seed_if_needed(db)
    assert hotel_repository.count_cities(db) == 0


def test_prepare_database_recreates_deleted_file(tmp_path, staff_env):
    path = tmp_path / "hotel.db"
    prepare_database(path).close()
    path.unlink()
    conn = prepare_database(path)
    assert hotel_repository.count_hotels(conn) == 28
    conn.close()
