"""Runs the front-desk screens with typed answers."""
from datetime import date

import pytest

from app.config import app_config
from app.errors import AppError
from app.menus import checkout_menu, front_desk_menu, guest_menu, invoice_view, stay_menu
from app.repositories import discount_repository
from app.services import guest_service, stay_service
from app.session import Session
from tests.services.helpers import go_to, make_booking, room_status, status_of

# Hotel pick: city 4 = Delhi, hotel 3 = Grand Delhi Palace (hotel id 1).


def runner(db, user, monkeypatch, capsys):
    session = Session()
    session.log_in(user)

    def run(function, answers):
        typed = iter(answers)
        monkeypatch.setattr("builtins.input", lambda prompt="": print(prompt) or next(typed))
        try:
            function(db, session)
        except AppError as error:
            print("!", error.message)
        return capsys.readouterr().out
    return run


@pytest.fixture
def staff_run(booking_db, admin_user, monkeypatch, capsys):
    return runner(booking_db, admin_user, monkeypatch, capsys)


@pytest.fixture
def guest_run(booking_db, guest_user, monkeypatch, capsys):
    return runner(booking_db, guest_user, monkeypatch, capsys)


@pytest.fixture
def booking(booking_db, admin_user, guest_user):
    """BK000001: room 101, 5 -> 8 March 2026, guest Ravi Kumar."""
    return make_booking(booking_db, admin_user, guest_user.guest_id)


@pytest.fixture(autouse=True)
def invoices_in_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(app_config, "get_invoice_folder", lambda: tmp_path)


def test_check_in_shows_notes_and_occupies_the_room(staff_run, booking_db, admin_user, booking, guest_user, fake_clock):
    guest_service.add_note(booking_db, admin_user, guest_user.guest_id, "Likes a quiet room")
    go_to(fake_clock, 5)
    out = staff_run(stay_menu.check_in_action, ["BK000001", "1"])
    assert "Likes a quiet room" in out and "Checked in. Room 101 is now Occupied." in out
    assert room_status(booking_db, 1) == "Occupied"


def test_check_in_too_early_gives_the_reason(staff_run, booking_db, booking):
    out = staff_run(stay_menu.check_in_action, ["BK000001", "1"])
    assert "Check-in is allowed only on or after 2026-03-05." in out
    assert status_of(booking_db, booking.id) == "BOOKED"


def test_nothing_found_when_no_booking_matches(staff_run):
    assert "Nothing found." in staff_run(stay_menu.check_in_action, ["zzzz"])


def test_add_service_wrong_quantity_asked_again(staff_run, booking_db, admin_user, booking, fake_clock):
    go_to(fake_clock, 5)
    stay_service.check_in(booking_db, admin_user, booking.id)
    out = staff_run(stay_menu.add_service_action, ["BK000001", "1", "1", "21", "2"])
    assert "Enter a whole number from 1 to 20." in out and "Service added." in out
    assert booking_db.execute("SELECT quantity FROM booking_services").fetchone()[0] == 2


def test_add_service_needs_a_checked_in_guest(staff_run, booking):
    assert "The guest is not checked in." in staff_run(stay_menu.add_service_action, ["BK000001"])


def test_extend_stay_error_at_once_then_success(staff_run, booking_db, booking):
    out = staff_run(stay_menu.extend_stay_action, ["BK000001", "1", "2026-03-08", "2026-03-10"])
    assert "New check-out must be after the current check-out (2026-03-08)." in out
    assert "Stay extended. New check-out: 2026-03-10." in out
    assert out.count("New check-out date") == 2


def test_due_today_and_housekeeping(staff_run, booking_db, booking, fake_clock):
    go_to(fake_clock, 5)
    out = staff_run(stay_menu.due_today_action, ["4", "3"])
    assert "Arrivals today at Grand Delhi Palace" in out and "BK000001" in out
    booking_db.execute("UPDATE rooms SET status = 'Needs Cleaning' WHERE id = 1")
    out = staff_run(stay_menu.housekeeping_action, ["4", "3", "1"])
    assert "Room marked as cleaned." in out and room_status(booking_db, 1) == "Available"
    assert "No rooms need cleaning." in staff_run(stay_menu.housekeeping_action, ["4", "3"])


@pytest.fixture
def checked_in(booking_db, admin_user, booking, fake_clock):
    go_to(fake_clock, 5)
    stay_service.check_in(booking_db, admin_user, booking.id)
    go_to(fake_clock, 8, 11, 0)
    return booking


def test_full_check_out_with_code_services_and_invoice(staff_run, booking_db, admin_user, checked_in, tmp_path):
    discount_repository.add_code(booking_db, "WELCOME10", 10, "2026-12-31", 100)
    stay_service.add_service(booking_db, admin_user, checked_in.id, 1, 2)
    out = staff_run(checkout_menu.checkout_action,
                    ["BK000001", "1", "", "NOPE", "welcome10", "1", "y", "n"])
    assert "Discount code is not valid." in out                     # wrong code reported at once
    assert "Final bill" in out and "Balance to collect" in out
    assert "Check-out complete. Invoice saved to" in out
    assert "INVOICE" in out and "WELCOME10" in out and "Breakfast" in out
    assert (tmp_path / "BK000001.txt").exists()
    assert status_of(booking_db, checked_in.id) == "CHECKED_OUT"
    assert room_status(booking_db, 1) == "Needs Cleaning"


def test_check_out_can_be_declined(staff_run, booking_db, checked_in):
    staff_run(checkout_menu.checkout_action, ["BK000001", "1", "", "", "1", "n"])
    assert status_of(booking_db, checked_in.id) == "CHECKED_IN"


def test_late_time_typed_adds_the_late_charge(staff_run, checked_in):
    out = staff_run(checkout_menu.checkout_action, ["BK000001", "1", "12:01", "", "1", "n"])
    line = [l for l in out.splitlines() if l.startswith("Late check-out charge")][0]
    assert "Rs. 750.00" in line


def test_bad_time_and_points_asked_again(staff_run, booking_db, checked_in, guest_user):
    booking_db.execute("UPDATE guests SET loyalty_points = 500 WHERE id = ?", (guest_user.guest_id,))
    out = staff_run(checkout_menu.checkout_action, ["BK000001", "1", "25:00", "", "", "9999", "100", "1", "n"])
    assert "Enter time as HH:MM" in out
    assert "Enter a whole number from 0 to 500." in out
    assert "Loyalty points (100)" in out


def test_refund_message_when_balance_is_negative(staff_run, booking_db, checked_in):
    discount_repository.add_code(booking_db, "FREE100", 100, "2026-12-31", 5)
    out = staff_run(checkout_menu.checkout_action, ["BK000001", "1", "", "FREE100", "1", "y", "n"])
    assert "Return Rs. 500.00 to the guest." in out


def test_nothing_to_check_out_for_a_booked_guest(staff_run, booking):
    assert "The guest is not checked in." in staff_run(checkout_menu.checkout_action, ["BK000001"])


def test_guest_sees_own_invoice(staff_run, guest_run, booking_db, checked_in):
    assert "You have no invoices yet." in guest_run(invoice_view.my_invoices_action, [])
    staff_run(checkout_menu.checkout_action, ["BK000001", "1", "", "", "1", "y", "n"])
    out = guest_run(invoice_view.my_invoices_action, ["1"])
    assert "HOTEL BOOKING SYSTEM - INVOICE" in out and "Ravi Kumar" in out


def test_menus_show_the_right_options(booking_db, admin_user, guest_user, monkeypatch, capsys):
    run = runner(booking_db, admin_user, monkeypatch, capsys)
    assert "Check-out and invoice" in run(front_desk_menu.run, ["7"])
    guest = runner(booking_db, guest_user, monkeypatch, capsys)
    out = guest(guest_menu.run, ["10"])
    assert "My invoices" in out and "Front desk" not in out
