import csv
from datetime import date

import pytest

from app.errors import BusinessRuleError, PermissionDenied
from app.services import export_service
from tests.services.helpers import make_booking


def read(path):
    with open(path, newline="", encoding="utf-8-sig") as handle:
        return list(csv.reader(handle))


def test_bookings_file_has_a_header_and_one_line_per_booking(booking_db, admin_user, guest_user, tmp_path):
    make_booking(booking_db, admin_user, guest_user.guest_id)
    make_booking(booking_db, admin_user, guest_user.guest_id, room=2)
    path = export_service.export_bookings(booking_db, admin_user, tmp_path)
    rows = read(path)
    assert path.name == "bookings_2026-03-01.csv"
    assert rows[0] == export_service.BOOKING_HEADERS and len(rows) == 3
    assert rows[1][0] == "BK000001" and rows[1][1] == "Ravi Kumar"
    assert rows[1][8] == "10200.00" and rows[1][9] == "500.00"
    assert all(len(row) == len(rows[0]) for row in rows)


def test_empty_database_gives_only_a_header(booking_db, admin_user, tmp_path):
    assert len(read(export_service.export_bookings(booking_db, admin_user, tmp_path))) == 1


def test_formula_names_are_made_safe_and_commas_and_quotes_survive(booking_db, admin_user, guest_user, tmp_path):
    booking_db.execute("UPDATE guests SET name = ? WHERE id = ?", ("=HYPERLINK(\"x\")", guest_user.guest_id))
    make_booking(booking_db, admin_user, guest_user.guest_id)
    assert read(export_service.export_bookings(booking_db, admin_user, tmp_path))[1][1] == "'=HYPERLINK(\"x\")"
    booking_db.execute("UPDATE guests SET name = ? WHERE id = ?", ("Smith, John \"JJ\"", guest_user.guest_id))
    assert read(export_service.export_bookings(booking_db, admin_user, tmp_path))[1][1] == "Smith, John \"JJ\""


def test_no_password_or_hash_is_in_the_file(booking_db, admin_user, guest_user, tmp_path):
    make_booking(booking_db, admin_user, guest_user.guest_id)
    text = export_service.export_bookings(booking_db, admin_user, tmp_path).read_text(encoding="utf-8-sig")
    assert "AdminPass123" not in text and "Guest12345" not in text
    assert booking_db.execute("SELECT password_hash FROM users").fetchone()[0] not in text


def test_revenue_file_has_the_money_lines(booking_db, admin_user, tmp_path):
    path = export_service.export_revenue(booking_db, admin_user, date(2026, 3, 1), tmp_path)
    rows = read(path)
    assert path.name == "revenue_2026-03_2026-03-01.csv"
    assert [r[0] for r in rows[1:]] == ["Room revenue", "Service revenue", "Late check-out charges",
                                        "Discounts", "Tax collected", "Cancellation income", "Total"]
    assert rows[-1][1] == "0.00"


def test_export_is_audited(booking_db, admin_user, tmp_path):
    export_service.export_bookings(booking_db, admin_user, tmp_path)
    assert booking_db.execute("SELECT COUNT(*) FROM audit_log WHERE action = 'EXPORT_DONE'").fetchone()[0] == 1


def test_a_file_that_cannot_be_written_gives_a_friendly_error(booking_db, admin_user, tmp_path):
    (tmp_path / "bookings_2026-03-01.csv").mkdir()          # a folder with the file's name
    with pytest.raises(BusinessRuleError):
        export_service.export_bookings(booking_db, admin_user, tmp_path)


def test_only_admin_may_export(booking_db, receptionist_user, guest_user, tmp_path):
    for user in (receptionist_user, guest_user, None):
        with pytest.raises(PermissionDenied):
            export_service.export_bookings(booking_db, user, tmp_path)
        with pytest.raises(PermissionDenied):
            export_service.export_revenue(booking_db, user, date(2026, 3, 1), tmp_path)
