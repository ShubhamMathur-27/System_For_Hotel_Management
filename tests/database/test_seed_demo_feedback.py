from app.database.seed import seed_demo_feedback, seed_runner
from app.repositories import feedback_repository


def test_demo_reviews_give_hotels_different_ratings_and_run_only_once(db, staff_env):
    seed_runner.seed_if_needed(db)
    total = sum(len(v) for v in seed_demo_feedback.DEMO_REVIEWS.values())
    assert feedback_repository.count_all(db) == total
    seed_runner.seed_if_needed(db)
    seed_demo_feedback.seed(db)
    assert feedback_repository.count_all(db) == total
    counts = {r["hotel_id"]: r["review_count"] for r in feedback_repository.list_hotel_rating_rows(db, 1)}
    assert counts[1] == 12 and counts[2] == 1 and counts[4] == 0


def test_demo_bookings_have_numbers_and_no_overlap(db, staff_env):
    seed_runner.seed_if_needed(db)
    rows = db.execute("SELECT booking_number, status FROM bookings").fetchall()
    assert all(r[0] and r[1] == "CHECKED_OUT" for r in rows)
    assert len({r[0] for r in rows}) == len(rows)
