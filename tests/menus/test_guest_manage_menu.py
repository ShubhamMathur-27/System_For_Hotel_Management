"""Runs the guest management screens with typed answers."""
import pytest

from app.menus import guest_manage_menu, history_view
from app.session import Session


def make_runner(db, user, monkeypatch, capsys):
    session = Session()
    session.log_in(user)

    def run(function, answers):
        typed = iter(answers)
        monkeypatch.setattr("builtins.input", lambda prompt="": print(prompt) or next(typed))
        function(db, session)
        return capsys.readouterr().out
    return run


@pytest.fixture
def staff_run(db, admin_user, monkeypatch, capsys):
    return make_runner(db, admin_user, monkeypatch, capsys)


def test_add_guest_then_duplicate_phone_refused_at_once(staff_run, db):
    out = staff_run(guest_manage_menu.add_guest_action,
                    ["Ravi Kumar", "9876543210", "ravi@example.com"])
    assert "Guest added." in out
    out = staff_run(guest_manage_menu.add_guest_action,
                    ["Neha Singh", "9876543210", "9000000001", "neha@example.com"])
    assert "A guest with this phone already exists." in out
    assert out.count("Phone (10 digits)") == 2           # asked again right away
    assert out.index("Email:") > out.rindex("Phone (10 digits)")
    assert db.execute("SELECT COUNT(*) FROM guests").fetchone()[0] == 2


def test_search_by_name_then_phone_then_nothing(staff_run):
    staff_run(guest_manage_menu.add_guest_action, ["Ravi Kumar", "9876543210", "ravi@example.com"])
    out = staff_run(guest_manage_menu.search_action, ["ravi", "1"])
    assert "Ravi Kumar" in out and "9876543210" in out
    out = staff_run(guest_manage_menu.search_action, ["98765", "1"])
    assert "Ravi Kumar" in out
    out = staff_run(guest_manage_menu.search_action, ["zzzz", ""])
    assert "Nothing found." in out


def test_update_email_and_add_and_view_note(staff_run, db):
    staff_run(guest_manage_menu.add_guest_action, ["Ravi Kumar", "9876543210", "ravi@example.com"])
    out = staff_run(guest_manage_menu.update_action,
                    ["ravi", "1", "y", "", "", "new@example.com"])
    assert "Guest updated." in out
    assert db.execute("SELECT email FROM guests").fetchone()[0] == "new@example.com"
    staff_run(guest_manage_menu.add_note_action, ["ravi", "1", "Likes a quiet room"])
    out = staff_run(guest_manage_menu.view_notes_action, ["ravi", "1"])
    assert "Likes a quiet room" in out


def test_empty_guest_history(staff_run):
    staff_run(guest_manage_menu.add_guest_action, ["Ravi Kumar", "9876543210", "ravi@example.com"])
    out = staff_run(guest_manage_menu.history_action, ["ravi", "1"])
    assert "No stays yet." in out and "Loyalty points: 0" in out


def test_guest_sees_only_own_stays_and_points(db, guest_user, monkeypatch, capsys):
    run = make_runner(db, guest_user, monkeypatch, capsys)
    out = run(history_view.my_stays_action, [])
    assert "No stays yet." in out and "Total spent: Rs. 0.00" in out


def test_guest_menu_has_no_staff_options(db, guest_user, monkeypatch, capsys):
    from app.menus import guest_menu
    run = make_runner(db, guest_user, monkeypatch, capsys)
    out = run(guest_menu.run, ["10"])                   # 10 = Log out (last option)
    assert "My stays and points" in out
    assert "Guest management" not in out


def test_staff_menu_has_guest_management(db, admin_user, monkeypatch, capsys):
    from app.menus import admin_menu
    run = make_runner(db, admin_user, monkeypatch, capsys)
    assert "Guest management" in run(admin_menu.run, ["10"])   # 10 = Log out (last option)
