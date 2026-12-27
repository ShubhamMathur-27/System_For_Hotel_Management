"""Runs the booking screens with typed answers."""
import pytest

from app.menus import booking_menu
from app.session import Session

# City list: 4 = Delhi. Delhi hotels: 1 Capital Comfort Inn, 2 Connaught Residency, 3 Grand Delhi Palace (hotel id 1).
# Free rooms of Grand Delhi Palace are listed cheapest first: 1 = room 101 (Standard, Rs. 3000).
# Payment methods for a guest: 1 UPI, 2 CARD. For staff: 1 CASH, 2 CARD, 3 UPI.
PICK_HOTEL = ["4", "3"]
DATES = ["2026-03-05", "2026-03-08"]


def runner(db, user, monkeypatch, capsys):
    session = Session()
    session.log_in(user)

    def run(function, answers):
        typed = iter(answers)
        monkeypatch.setattr("builtins.input", lambda prompt="": print(prompt) or next(typed))
        try:
            function(db, session)
        except Exception as error:          # menu_runner prints AppError; here we show it the same way
            from app.errors import AppError
            if not isinstance(error, AppError):
                raise
            print("!", error.message)
        return capsys.readouterr().out
    return run


@pytest.fixture
def guest_run(booking_db, guest_user, monkeypatch, capsys):
    return runner(booking_db, guest_user, monkeypatch, capsys)


@pytest.fixture
def staff_run(booking_db, receptionist_user, monkeypatch, capsys):
    return runner(booking_db, receptionist_user, monkeypatch, capsys)


def bookings_in(db):
    return db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]


def test_guest_books_a_room(guest_run, booking_db):
    out = guest_run(booking_menu.book_room_action, PICK_HOTEL + DATES + ["1", "500", "1", "y"])
    assert "Booking BK000001 confirmed. Payment reference PAY-20260301-" in out
    assert "Rs. 3,600.00" in out and "Room charge:         Rs. 10,200.00" in out
    assert bookings_in(booking_db) == 1


def test_wrong_dates_are_reported_at_once(guest_run):
    out = guest_run(booking_menu.book_room_action,
                    PICK_HOTEL + ["2026-02-01", "2026-03-05", "2026-03-05", "2026-04-20", "2026-03-08", "1", "500", "1", "n"])
    assert "Check-in date cannot be in the past." in out
    assert "Check-out must be after check-in." in out
    assert "Stay can be at most 30 nights." in out
    assert out.count("Check-out date") == 3          # asked again right away, no other question in between


def test_bad_booking_amount_asked_again(guest_run, booking_db):
    out = guest_run(booking_menu.book_room_action, PICK_HOTEL + DATES + ["1", "400", "abc", "99999", "500", "1", "n"])
    assert "Booking amount must be at least Rs. 500.00." in out
    assert "Enter a valid amount in rupees" in out
    assert "cannot be more than the room charge" in out
    assert bookings_in(booking_db) == 0


def test_cancelling_the_payment_screen_saves_nothing(guest_run, booking_db):
    out = guest_run(booking_menu.book_room_action, PICK_HOTEL + DATES + ["1", "500", "1", "n"])
    assert "Payment cancelled. No booking was saved." in out
    assert bookings_in(booking_db) == 0


def test_guest_cannot_choose_cash(guest_run):
    out = guest_run(booking_menu.book_room_action, PICK_HOTEL + DATES + ["1", "500", "3", "2", "n"])
    assert "CASH" not in out
    assert "Please choose a number from the menu (1-2)." in out


def test_no_free_rooms_message(guest_run, booking_db):
    booking_db.execute("UPDATE rooms SET status = 'Under Maintenance' WHERE hotel_id = 1")
    out = guest_run(booking_menu.book_room_action, PICK_HOTEL + DATES)
    assert "No rooms are free for these dates. Try other dates." in out


def test_my_bookings_and_cancel_with_refund(guest_run, booking_db):
    guest_run(booking_menu.book_room_action, PICK_HOTEL + DATES + ["1", "500", "1", "y"])
    out = guest_run(booking_menu.my_bookings_action, [])
    assert "BK000001" in out and "BOOKED" in out
    out = guest_run(booking_menu.cancel_my_booking_action, ["1", "y"])      # check-in is 4 days away: half back
    assert "the refund is Rs. 250.00" in out
    assert "Booking cancelled. Refund: Rs. 250.00." in out
    out = guest_run(booking_menu.cancel_my_booking_action, [])
    assert "There is no booking that can be cancelled." in out


def test_cancel_can_be_declined(guest_run, booking_db):
    guest_run(booking_menu.book_room_action, PICK_HOTEL + DATES + ["1", "500", "1", "y"])
    guest_run(booking_menu.cancel_my_booking_action, ["1", "n"])
    assert booking_db.execute("SELECT status FROM bookings").fetchone()[0] == "BOOKED"


def test_no_bookings_message(guest_run):
    assert "No bookings found." in guest_run(booking_menu.my_bookings_action, [])


def test_staff_books_for_guest_sees_notes_and_can_use_cash(staff_run, booking_db, receptionist_user, guest_user):
    from app.services import guest_service
    guest_service.add_note(booking_db, receptionist_user, guest_user.guest_id, "Likes a quiet room")
    out = staff_run(booking_menu.staff_book_action, ["ravi", "1"] + PICK_HOTEL + DATES + ["1", "500", "1", "y"])
    assert "Likes a quiet room" in out
    assert "Booking BK000001 confirmed." in out
    assert booking_db.execute("SELECT payment_method FROM bookings").fetchone()[0] == "CASH"


def test_staff_finds_booking_by_number_name_phone_date(staff_run, booking_db, guest_user):
    staff_run(booking_menu.staff_book_action, ["ravi", "1"] + PICK_HOTEL + DATES + ["1", "500", "1", "y"])
    for text in ("BK000001", "ravi", "98765", "2026-03-06"):
        assert "BK000001" in staff_run(booking_menu.find_booking_action, [text]), text
    assert "Nothing found." in staff_run(booking_menu.find_booking_action, ["zzzz"])


def test_staff_cancels_any_booking(staff_run, booking_db, guest_user):
    staff_run(booking_menu.staff_book_action, ["ravi", "1"] + PICK_HOTEL + DATES + ["1", "500", "1", "y"])
    out = staff_run(booking_menu.staff_cancel_action, ["BK000001", "1", "y"])
    assert "Booking cancelled." in out
    assert booking_db.execute("SELECT status FROM bookings").fetchone()[0] == "CANCELLED"
