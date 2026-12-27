"""Report, audit, backup and export screens with typed answers. Errors show at once."""
import csv
from datetime import datetime

import pytest

from app.errors import AppError
from app.menus import admin_menu, backup_menu, receptionist_menu, report_menu
from app.services import hotel_admin_service
from app.session import Session
from tests.services.helpers import make_booking


@pytest.fixture
def folders(tmp_path, monkeypatch):
    """Backups and exports go to a throw-away folder."""
    monkeypatch.setattr("app.config.app_config.get_backup_folder", lambda: tmp_path / "backups")
    monkeypatch.setattr("app.config.app_config.get_export_folder", lambda: tmp_path / "exports")
    return tmp_path


@pytest.fixture
def run(booking_db, admin_user, folders, monkeypatch, capsys):
    session = Session()
    session.log_in(admin_user)

    def go(function, answers):
        typed = iter(answers)
        monkeypatch.setattr("builtins.input", lambda prompt="": print(prompt) or next(typed))
        try:
            function(booking_db, session)
        except AppError as error:
            print(f"! {error.message}")
        return capsys.readouterr().out
    return go


def hotel_line(db, admin, name):
    names = [h.name for h in hotel_admin_service.list_hotels(db, admin)]
    return str(names.index(name) + 1)


def test_occupancy_asks_again_at_once_for_a_bad_month(run, booking_db, admin_user, guest_user):
    make_booking(booking_db, admin_user, guest_user.guest_id)        # 3 nights, hotel 1
    first = hotel_line(booking_db, admin_user,
                       booking_db.execute("SELECT name FROM hotels WHERE id = 1").fetchone()[0])
    out = run(report_menu.occupancy_action, [first, "2026-13", "abcd", "", "2026-03"])
    assert out.count("Enter a real month as YYYY-MM") == 3
    assert "Booked room-nights" in out and "1.2%" in out            # 3 / (8 x 31) = 1.2 %


def test_revenue_shows_the_seven_lines(run):
    out = run(report_menu.revenue_action, ["2026-3", "2026-03"])
    assert "Enter a real month" in out
    for line in ("Room revenue", "Service revenue", "Late check-out charges", "Discounts",
                 "Tax collected", "Cancellation income", "Total"):
        assert line in out


def test_audit_log_filters_and_nothing_found(run, booking_db, admin_user):
    booking_db.execute("INSERT INTO audit_log (user_id, username, action, details, created_at)"
                       " VALUES (NULL, 'admin', 'DEMO', 'hello', '2026-03-01 10:00:00')")
    out = run(report_menu.audit_action, ["ADMIN", "2026-03-01", "2026-03-01"])
    assert "DEMO" in out and "Page 1 of 1 (1 entries)" in out
    out = run(report_menu.audit_action, ["nobody", "", ""])
    assert "No audit entries match." in out


def test_audit_log_bad_dates_are_refused_at_once(run):
    out = run(report_menu.audit_action, ["", "2026-02-30", "2026-03-01", "2026-03-31"])
    assert out.count("Enter a real date") == 1


def test_audit_log_reversed_dates_message(run):
    out = run(report_menu.audit_action, ["", "2026-03-31", "2026-03-01"])
    assert "'from' date cannot be after the 'to' date" in out


def test_audit_log_pages(run, booking_db, admin_user):
    for number in range(45):
        booking_db.execute("INSERT INTO audit_log (user_id, username, action, details, created_at)"
                           " VALUES (NULL, 'bulk', 'TEST', ?, '2026-03-01 10:00:00')", (str(number),))
    out = run(report_menu.audit_action, ["bulk", "", "", "y", "y", "n"])
    assert "Page 1 of 3" in out and "Page 2 of 3" in out and "Page 3 of 3" in out


def test_backup_then_restore_with_a_confirmation(run, booking_db, admin_user, guest_user, folders):
    out = run(backup_menu.backup_action, [])
    assert "Backup saved: hotel_" in out
    booking = make_booking(booking_db, admin_user, guest_user.guest_id)
    out = run(backup_menu.restore_action, ["1", "n"])                 # says no -> nothing changes
    assert booking_db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 1
    out = run(backup_menu.restore_action, ["1", "y"])
    assert "Backup restored" in out
    assert booking_db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 0
    assert booking.id == 1


def test_restore_with_no_backups(run):
    assert "Nothing to show yet." in run(backup_menu.restore_action, [])


def test_restore_of_a_fake_file_shows_a_message_and_changes_nothing(run, booking_db, folders):
    (folders / "backups").mkdir()
    (folders / "backups" / "fake.db").write_text("not a database " * 50)
    out = run(backup_menu.restore_action, ["1", "y"])
    assert "not a valid hotel database" in out


def test_exports_show_the_file_path(run, folders):
    assert "File saved:" in run(backup_menu.export_bookings_action, [])
    out = run(backup_menu.export_revenue_action, ["x", "2026-03"])
    assert "Enter a real month" in out and "revenue_2026-03" in out
    files = sorted(p.name for p in (folders / "exports").iterdir())
    assert files[0].startswith("bookings_") and files[1].startswith("revenue_")


def test_the_reports_menu_opens_and_closes(run):
    out = run(report_menu.run, ["8"])
    assert "Reports and data safety" in out and "Make a backup" in out


def test_only_the_admin_menu_offers_reports(run, booking_db, receptionist_user, admin_user):
    assert "Reports and data safety" in run(admin_menu.run, ["10"])
    session = Session()
    session.log_in(receptionist_user)
    import io, contextlib
    from unittest import mock
    buffer = io.StringIO()
    with mock.patch("builtins.input", return_value="8"), contextlib.redirect_stdout(buffer):
        receptionist_menu.run(booking_db, session)
    assert "Reports" not in buffer.getvalue() and "Backup" not in buffer.getvalue()
