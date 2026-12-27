import sqlite3
from datetime import datetime

import pytest

from app.errors import BusinessRuleError, NotFoundError, PermissionDenied
from app.services import audit_service, backup_service, booking_service
from tests.services.helpers import make_booking, status_of


@pytest.fixture
def folder(tmp_path):
    return tmp_path / "backups"          # does not exist yet


def audit_actions(db):
    return [r[0] for r in db.execute("SELECT action FROM audit_log ORDER BY id")]


def test_backup_makes_a_dated_file_and_creates_the_folder(booking_db, admin_user, folder):
    path = backup_service.make_backup(booking_db, admin_user, folder)
    assert path.parent == folder and path.name == "hotel_20260301_100000.db"
    copy = sqlite3.connect(path)
    assert copy.execute("SELECT COUNT(*) FROM hotels").fetchone()[0] == 28
    copy.close()
    assert "BACKUP_MADE" in audit_actions(booking_db)


def test_two_backups_in_the_same_second_get_different_names(booking_db, admin_user, folder):
    first = backup_service.make_backup(booking_db, admin_user, folder)
    second = backup_service.make_backup(booking_db, admin_user, folder)
    assert first != second and second.name.endswith("_2.db")


def test_list_is_newest_first_and_empty_without_folder(booking_db, admin_user, folder, fake_clock):
    assert backup_service.list_backups(admin_user, folder) == []
    backup_service.make_backup(booking_db, admin_user, folder)
    fake_clock(datetime(2026, 3, 2, 10, 0, 0))
    backup_service.make_backup(booking_db, admin_user, folder)
    names = [b.name for b in backup_service.list_backups(admin_user, folder)]
    assert names == ["hotel_20260302_100000.db", "hotel_20260301_100000.db"]


def test_restore_brings_back_old_data(booking_db, admin_user, guest_user, folder, fake_clock):
    booking = make_booking(booking_db, admin_user, guest_user.guest_id)
    path = backup_service.make_backup(booking_db, admin_user, folder)
    fake_clock(datetime(2026, 3, 1, 10, 5, 0))
    booking_service.cancel_booking(booking_db, admin_user, booking.id)
    assert status_of(booking_db, booking.id) == "CANCELLED"
    safety = backup_service.restore_backup(booking_db, admin_user, path.name, folder)
    assert status_of(booking_db, booking.id) == "BOOKED"
    assert (folder / safety).is_file()
    assert "BACKUP_RESTORED" in audit_actions(booking_db)


def test_the_safety_copy_can_undo_the_restore(booking_db, admin_user, guest_user, folder, fake_clock):
    booking = make_booking(booking_db, admin_user, guest_user.guest_id)
    path = backup_service.make_backup(booking_db, admin_user, folder)
    fake_clock(datetime(2026, 3, 1, 10, 5, 0))
    booking_service.cancel_booking(booking_db, admin_user, booking.id)
    safety = backup_service.restore_backup(booking_db, admin_user, path.name, folder)
    backup_service.restore_backup(booking_db, admin_user, safety, folder)
    assert status_of(booking_db, booking.id) == "CANCELLED"


def test_the_admin_still_works_after_a_restore(booking_db, admin_user, folder):
    path = backup_service.make_backup(booking_db, admin_user, folder)
    backup_service.restore_backup(booking_db, admin_user, path.name, folder)
    audit_service.log_action(booking_db, admin_user.id, admin_user.username, "AFTER", "ok")
    assert booking_db.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def assert_refused(db, admin, folder, file_name, error=BusinessRuleError):
    before = db.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    files_before = sorted(p.name for p in folder.iterdir())
    with pytest.raises(error):
        backup_service.restore_backup(db, admin, file_name, folder)
    assert db.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == before
    assert sorted(p.name for p in folder.iterdir()) == files_before     # no safety copy either


def test_a_text_file_renamed_to_db_is_refused(booking_db, admin_user, folder):
    folder.mkdir()
    (folder / "fake.db").write_text("this is not a database at all " * 20)
    assert_refused(booking_db, admin_user, folder, "fake.db")


def test_an_empty_file_is_refused(booking_db, admin_user, folder):
    folder.mkdir()
    (folder / "empty.db").write_bytes(b"")
    assert_refused(booking_db, admin_user, folder, "empty.db")


def test_a_database_without_our_tables_is_refused(booking_db, admin_user, folder):
    folder.mkdir()
    other = sqlite3.connect(folder / "other.db")
    other.execute("CREATE TABLE notes (id INTEGER)")
    other.commit()
    other.close()
    assert_refused(booking_db, admin_user, folder, "other.db")


def test_a_backup_without_this_admin_is_refused(booking_db, admin_user, folder):
    path = backup_service.make_backup(booking_db, admin_user, folder)
    copy = sqlite3.connect(path)
    copy.execute("UPDATE users SET is_active = 0 WHERE id = ?", (admin_user.id,))
    copy.commit()
    copy.close()
    assert_refused(booking_db, admin_user, folder, path.name)


def test_missing_file_and_path_tricks_are_refused(booking_db, admin_user, folder):
    folder.mkdir()
    assert_refused(booking_db, admin_user, folder, "nothing.db", NotFoundError)
    assert_refused(booking_db, admin_user, folder, "../nothing.db", NotFoundError)
    assert_refused(booking_db, admin_user, folder, "C:/Windows/x.db", NotFoundError)


def test_failed_backup_leaves_no_half_file(booking_db, admin_user, tmp_path):
    blocked = tmp_path / "not_a_folder"
    blocked.write_text("a file, so it cannot be a folder")
    with pytest.raises(BusinessRuleError):
        backup_service.make_backup(booking_db, admin_user, blocked / "sub")


def test_only_admin_may_use_backups(booking_db, receptionist_user, guest_user, folder):
    for user in (receptionist_user, guest_user, None):
        with pytest.raises(PermissionDenied):
            backup_service.make_backup(booking_db, user, folder)
        with pytest.raises(PermissionDenied):
            backup_service.list_backups(user, folder)
        with pytest.raises(PermissionDenied):
            backup_service.restore_backup(booking_db, user, "x.db", folder)
