"""Admin setup screens run with typed answers. Errors must show at the moment of typing."""
import pytest

from app.errors import AppError
from app.menus import (admin_codes_menu, admin_extras_menu, admin_hotels_menu, admin_menu,
                       admin_room_types_menu, admin_rooms_menu, admin_seasons_menu,
                       admin_settings_menu, admin_setup_menu, admin_users_menu,
                       guest_menu, receptionist_menu)
from app.services import hotel_admin_service, settings_service
from app.session import Session
from tests.services.helpers import make_booking


@pytest.fixture
def run(booking_db, admin_user, monkeypatch, capsys):
    session = Session()
    session.log_in(admin_user)
    monkeypatch.setattr("getpass.getpass", lambda prompt="": "Desk12345")

    def go(function, answers):
        typed = iter(answers)
        monkeypatch.setattr("builtins.input", lambda prompt="": print(prompt) or next(typed))
        try:
            function(booking_db, session)
        except AppError as error:                       # the real menu runner does the same
            print(f"! {error.message}")
        return capsys.readouterr().out
    return go


def hotel_number(db, admin, name):
    """The 1-based line of a hotel in the Admin's hotel list."""
    names = [h.name for h in hotel_admin_service.list_hotels(db, admin)]
    return str(names.index(name) + 1)


def one(db, sql, *values):
    return db.execute(sql, values).fetchone()[0]


def test_setup_menu_opens_and_closes(run):
    out = run(admin_setup_menu.run, ["1", "1", "4", "8"])        # Users > Show staff > Back > Back
    assert "Staff users" in out and "reception" in out


def test_only_the_admin_menu_has_admin_setup(booking_db, admin_user, guest_user, receptionist_user,
                                             run, monkeypatch, capsys):
    assert "Admin setup" in run(admin_menu.run, ["10"])
    for menu, user, last in ((receptionist_menu, receptionist_user, "8"), (guest_menu, guest_user, "10")):
        session = Session()
        session.log_in(user)
        monkeypatch.setattr("builtins.input", lambda prompt="", last=last: last)
        menu.run(booking_db, session)
        assert "Admin setup" not in capsys.readouterr().out


def test_add_user_asks_again_at_once_for_a_bad_or_used_username(run, booking_db):
    out = run(admin_users_menu.add_action, ["ab", "admin", "desk2", "1"])
    assert "Username must be 4-20" in out and "This username is already used." in out
    assert out.count("Username: ") == 3 and "User added." in out
    assert one(booking_db, "SELECT role FROM users WHERE username = 'desk2'") == "RECEPTIONIST"


def test_switch_user_off_and_on_and_never_yourself(run, booking_db):
    run(admin_users_menu.add_action, ["desk2", "1"])
    assert "User disabled." in run(admin_users_menu.switch_action, ["2", "y"])    # list: admin, desk2, reception
    assert one(booking_db, "SELECT is_active FROM users WHERE username = 'desk2'") == 0
    assert "User enabled." in run(admin_users_menu.switch_action, ["2"])
    out = run(admin_users_menu.switch_action, ["1", "y"])
    assert "You cannot disable your own account." in out


def test_add_hotel_asks_again_at_once_when_the_name_exists(run, booking_db):
    out = run(admin_hotels_menu.add_action, ["4", "grand delhi palace", "Sunrise Inn"])
    assert "A hotel with this name already exists." in out and "Hotel added." in out
    assert out.count("Hotel name: ") == 2
    assert one(booking_db, "SELECT COUNT(*) FROM hotels WHERE name = 'Sunrise Inn'") == 1


def test_rename_and_switch_off_hotel(run, booking_db, admin_user):
    number = hotel_number(booking_db, admin_user, "Grand Delhi Palace")
    assert "Hotel renamed." in run(admin_hotels_menu.rename_action, [number, "Royal Palace"])
    number = hotel_number(booking_db, admin_user, "Royal Palace")          # the list order changed
    assert "Hotel is switched off." in run(admin_hotels_menu.switch_action, [number, "y"])
    assert one(booking_db, "SELECT is_active FROM hotels WHERE name = 'Royal Palace'") == 0
    assert "Hotel is switched on." in run(admin_hotels_menu.switch_action, [number])


def test_hotel_with_open_booking_cannot_be_switched_off(run, booking_db, admin_user, guest_user):
    make_booking(booking_db, admin_user, guest_user.guest_id)
    number = hotel_number(booking_db, admin_user, "Grand Delhi Palace")
    out = run(admin_hotels_menu.switch_action, [number, "y"])
    assert "still has bookings that are not finished" in out
    assert one(booking_db, "SELECT is_active FROM hotels WHERE id = 1") == 1


def test_change_room_price_checks_the_price_at_once(run, booking_db, admin_user):
    number = hotel_number(booking_db, admin_user, "Grand Delhi Palace")
    out = run(admin_room_types_menu.change_price_action, [number, "1", "0", "abc", "200000", "4000"])
    assert out.count("New price per night") == 4
    assert "Enter a valid amount" in out and "Price must be more than Rs. 0" in out
    assert "Price changed." in out
    assert one(booking_db, "SELECT base_price_paise FROM room_types WHERE hotel_id = 1 AND name = 'Standard'") \
        == 400000


def test_add_room_type_name_used_is_shown_at_once(run, booking_db, admin_user):
    number = hotel_number(booking_db, admin_user, "Grand Delhi Palace")
    out = run(admin_room_types_menu.add_action, [number, "standard", "Villa", "9000"])
    assert "already has a room type" in out and "Room type added." in out


def test_add_room_checks_number_and_floor_at_once(run, booking_db, admin_user):
    number = hotel_number(booking_db, admin_user, "Grand Delhi Palace")
    first = one(booking_db, "SELECT room_number FROM rooms WHERE hotel_id = 1 ORDER BY id")
    out = run(admin_rooms_menu.add_action, [number, "1", first, "a b", "901", "0", "21", "9"])
    assert "already has a room with this number" in out and "Room number must be 1-10" in out
    assert out.count("Enter a whole number from 1 to 20.") == 2 and "Room added." in out
    assert one(booking_db, "SELECT floor FROM rooms WHERE hotel_id = 1 AND room_number = '901'") == 9


def test_maintenance_on_off_and_future_booking_warning(run, booking_db, admin_user, guest_user):
    make_booking(booking_db, admin_user, guest_user.guest_id, room=1)
    number = hotel_number(booking_db, admin_user, "Grand Delhi Palace")
    room_line = str(one(booking_db, "SELECT COUNT(*) FROM rooms WHERE hotel_id = 1 AND "
                                    "room_number < (SELECT room_number FROM rooms WHERE id = 1)") + 1)
    out = run(admin_rooms_menu.maintenance_action, [number, room_line])
    assert "Room is now under maintenance." in out and "still has 1 future booking" in out
    assert one(booking_db, "SELECT status FROM rooms WHERE id = 1") == "Under Maintenance"
    assert "Room is available again." in run(admin_rooms_menu.maintenance_action, [number, room_line])


def test_change_setting_refuses_wrong_values_at_once(run, booking_db):
    out = run(admin_settings_menu.change_action, ["2", "150", "abc", "", "10"])     # 2 = Tax percent
    assert out.count("Tax percent must be from 0 to 100.") == 3
    assert "Setting changed." in out and settings_service.get_int(booking_db, "tax_percent") == 10


def test_money_setting_is_typed_in_rupees_and_saved_in_paise(run, booking_db):
    out = run(admin_settings_menu.change_action, ["5", "-5", "1000"])         # 5 = Minimum booking amount
    assert "Enter a valid amount in rupees" in out
    assert settings_service.get_int(booking_db, "min_booking_paise") == 100000


def test_settings_list_shows_rupees_for_money(run):
    out = run(admin_settings_menu.list_action, [])
    assert "Rs. 500.00" in out and "Weekend extra percent" in out


def test_add_season_asks_again_at_once_for_each_mistake(run, booking_db):
    out = run(admin_seasons_menu.add_action,
              ["peak season", "Festival", "02-30", "04-01", "13-40", "04-05", "500", "50"])
    assert "A season with this name already exists." in out
    assert out.count("Enter the day as MM-DD") == 2 and "Enter a whole number from -90 to 100." in out
    assert "Season added." in out
    assert one(booking_db, "SELECT percent_change FROM seasons WHERE name = 'Festival'") == 50


def test_overlapping_season_shows_a_warning(run):
    out = run(admin_seasons_menu.add_action, ["Summer Sale", "06-15", "07-15", "-5"])
    assert "overlaps with Off Season" in out and "Season added." in out


def test_switch_season_off_and_on(run, booking_db):
    assert "Season is switched off." in run(admin_seasons_menu.switch_action, ["1"])
    assert one(booking_db, "SELECT is_active FROM seasons WHERE id = 1") == 0
    assert "Season is switched on." in run(admin_seasons_menu.switch_action, ["1"])


def test_add_service_checks_name_and_price_at_once(run, booking_db):
    out = run(admin_extras_menu.add_action, ["breakfast", "Gym", "0", "abc", "250"])
    assert "A service with this name already exists." in out
    assert "Price must be more than Rs. 0" in out and "Enter a valid amount" in out
    assert "Service created." in out
    assert one(booking_db, "SELECT price_paise FROM services WHERE name = 'Gym'") == 25000


def test_change_and_switch_service(run, booking_db):
    assert "Service price changed." in run(admin_extras_menu.change_price_action, ["1", "500"])
    assert one(booking_db, "SELECT price_paise FROM services WHERE id = 1") == 50000
    assert "Service is switched off." in run(admin_extras_menu.switch_action, ["1"])


def test_create_code_checks_each_answer_at_once(run, booking_db):
    out = run(admin_codes_menu.create_action,
              ["ab", "new15", "0", "15", "2020-01-01", "2026-12-31", "5"])
    assert "Code must be 3-20 characters" in out
    assert "Enter a whole number from 1 to 100." in out
    assert "Expiry date cannot be in the past." in out and "Discount code created." in out
    assert one(booking_db, "SELECT percent FROM discount_codes WHERE code = 'NEW15'") == 15


def test_create_code_name_used_is_shown_at_once(run, booking_db):
    run(admin_codes_menu.create_action, ["NEW15", "15", "2026-12-31", "5"])
    out = run(admin_codes_menu.create_action, ["new15", "NEW16", "10", "2026-12-31", "5"])
    assert "A discount code with this name already exists." in out and "Discount code created." in out


def test_change_code_limit_below_used_is_refused(run, booking_db):
    run(admin_codes_menu.create_action, ["NEW15", "15", "2026-12-31", "10"])
    booking_db.execute("UPDATE discount_codes SET used_count = 4 WHERE code = 'NEW15'")
    out = run(admin_codes_menu.change_action, ["1", "20", "2027-01-31", "2", "4"])
    assert "less than the times it was already used (4)" in out and "Discount code changed." in out


def test_switch_code_off_and_on(run):
    run(admin_codes_menu.create_action, ["NEW15", "15", "2026-12-31", "10"])
    assert "Discount code is switched off." in run(admin_codes_menu.switch_action, ["1"])
    assert "Discount code is switched on." in run(admin_codes_menu.switch_action, ["1"])
