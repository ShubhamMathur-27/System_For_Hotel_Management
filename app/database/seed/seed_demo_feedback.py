"""Demo reviews so hotels have different ratings (some with many reviews, some with only one).
Safe to run again: it does nothing if any feedback already exists."""
import sqlite3
from datetime import date, timedelta

from app.models.booking import NewBooking
from app.repositories import (booking_repository, feedback_repository, guest_repository,
                              room_repository, user_repository)
from app.utils import clock

DEMO_GUEST_FIRST_PHONE = 9000010001
FIRST_STAY = date(2025, 2, 1)
NIGHT_PAISE = 300000

# hotel id -> list of (overall, cleanliness, comment). Hotels 1-4 are Delhi, 5-8 Mumbai.
DEMO_REVIEWS = {
    1: [(5, 4, "Excellent stay"), (5, 4, "Great service"), (4, 4, None), (5, 5, "Very comfortable"),
        (4, 4, "Good value"), (5, 4, None), (5, 5, "Loved the breakfast"), (4, 4, None),
        (5, 4, "Will come again"), (4, 3, "Nice but noisy"), (5, 5, None), (5, 4, "Perfect")],
    2: [(5, 5, "Wonderful, very clean")],
    3: [(4, 4, "Cheap and good"), (4, 3, "Simple but fine"), (4, 4, None),
        (3, 3, "OK for the price"), (4, 4, "Friendly staff"), (4, 3, None),
        (4, 4, "Good for a short stay"), (3, 4, None)],
    5: [(4, 4, "Sea view was lovely"), (5, 5, "Spotless rooms"), (4, 4, None)],
    6: [(3, 3, "Average"), (4, 4, "Decent")],
    7: [(4, 5, "Very clean rooms"), (3, 5, "Spotless but small"), (4, 5, None), (4, 4, "Good"),
        (3, 4, None), (4, 5, "Clean and quiet")],
}


def _demo_guest_ids(conn: sqlite3.Connection) -> list[int]:
    """Ids of the demo guests that exist."""
    phones = [str(DEMO_GUEST_FIRST_PHONE + n) for n in range(40)]
    found = [guest_repository.find_by_phone(conn, phone) for phone in phones]
    return [row["id"] for row in found if row is not None]


def _add_finished_stay(conn: sqlite3.Connection, guest_id: int, room_id: int, day: date,
                       created_by: int) -> int:
    """One finished one-night stay in the past; returns the booking id."""
    new = NewBooking(guest_id, room_id, day.isoformat(), (day + timedelta(days=1)).isoformat(), 1,
                     NIGHT_PAISE, 0, NIGHT_PAISE, NIGHT_PAISE, "CASH", "DEMO", created_by,
                     clock.now_text())
    booking_id = booking_repository.add_booking(conn, new)
    booking_repository.mark_checked_out_simple(conn, booking_id)
    return booking_id


def seed(conn: sqlite3.Connection) -> None:
    """Add the demo reviews once (only when there is no feedback at all)."""
    guests = _demo_guest_ids(conn)
    created_by = user_repository.first_user_id(conn)
    if feedback_repository.count_all(conn) > 0 or not guests or created_by is None:
        return
    for hotel_id, reviews in DEMO_REVIEWS.items():
        room_id = room_repository.first_room_id(conn, hotel_id)
        if room_id is None:
            continue
        for number, (overall, cleanliness, comment) in enumerate(reviews):
            day = FIRST_STAY + timedelta(days=number)
            booking_id = _add_finished_stay(conn, guests[number % len(guests)], room_id, day,
                                            created_by)
            feedback_repository.add_feedback(conn, booking_id, overall, cleanliness, comment,
                                             clock.now_text())
