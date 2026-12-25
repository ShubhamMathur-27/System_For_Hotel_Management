from app.database.seed import seed_demo_codes
from app.database.seed.seed_runner import seed_if_needed


def codes(db):
    return {r["code"]: r for r in db.execute("SELECT * FROM discount_codes").fetchall()}


def test_three_demo_codes_one_expired(db):
    seed_demo_codes.seed(db)
    found = codes(db)
    assert set(found) == {"WELCOME10", "SAVE20", "OLD5"}
    assert found["WELCOME10"]["percent"] == 10 and found["SAVE20"]["percent"] == 20
    assert found["OLD5"]["expiry_date"] < "2026-01-01"


def test_running_twice_does_not_double(db):
    seed_demo_codes.seed(db)
    seed_demo_codes.seed(db)
    assert len(codes(db)) == 3


def test_first_start_and_old_databases_get_the_codes(db, staff_env):
    seed_if_needed(db)
    assert len(codes(db)) == 3
    db.execute("DELETE FROM discount_codes")
    seed_if_needed(db)
    assert len(codes(db)) == 3
