import pytest

from app.errors import BusinessRuleError, NotFoundError, PermissionDenied, ValidationError
from app.models.user import ROLE_ADMIN, ROLE_RECEPTIONIST, User
from app.services import auth_service, user_admin_service as svc


def login(db, username, password):
    attempts = auth_service.new_login_attempts(db)
    return auth_service.login(db, username, password, attempts)


def test_admin_adds_a_receptionist_who_can_log_in(booking_db, admin_user):
    staff_db = booking_db
    created = svc.add_staff_user(staff_db, admin_user, "desk2", "Desk12345", ROLE_RECEPTIONIST)
    assert created.role == ROLE_RECEPTIONIST and created.is_active
    assert login(staff_db, "desk2", "Desk12345").username == "desk2"


def test_admin_can_add_another_admin(staff_db, admin_user):
    assert svc.add_staff_user(staff_db, admin_user, "boss2", "Boss12345", ROLE_ADMIN).role == ROLE_ADMIN


@pytest.mark.parametrize("username, password, role", [
    ("ab", "Desk12345", ROLE_RECEPTIONIST), ("desk 2", "Desk12345", ROLE_RECEPTIONIST),
    ("desk2", "short1", ROLE_RECEPTIONIST), ("desk2", "onlyletters", ROLE_RECEPTIONIST),
    ("desk2", "Desk12345", "GUEST"), ("desk2", "Desk12345", "OWNER"), ("desk2", "Desk12345", None),
    ("", "Desk12345", ROLE_RECEPTIONIST), ("admin", "Desk12345", ROLE_RECEPTIONIST),
    ("ADMIN", "Desk12345", ROLE_RECEPTIONIST)])
def test_bad_new_user_is_refused_and_nothing_saved(staff_db, admin_user, username, password, role):
    before = staff_db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    with pytest.raises((ValidationError, BusinessRuleError)):
        svc.add_staff_user(staff_db, admin_user, username, password, role)
    assert staff_db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == before


def test_disabled_user_cannot_log_in_and_can_be_enabled_again(booking_db, admin_user):
    staff_db = booking_db
    svc.add_staff_user(staff_db, admin_user, "desk2", "Desk12345", ROLE_RECEPTIONIST)
    assert svc.set_user_active(staff_db, admin_user, "desk2", False).is_active is False
    with pytest.raises(BusinessRuleError, match="disabled"):
        login(staff_db, "desk2", "Desk12345")
    svc.set_user_active(staff_db, admin_user, "DESK2", True)
    assert login(staff_db, "desk2", "Desk12345").is_active


def test_admin_cannot_disable_himself(staff_db, admin_user):
    with pytest.raises(BusinessRuleError, match="your own account"):
        svc.set_user_active(staff_db, admin_user, "admin", False)


def test_last_active_admin_cannot_be_disabled(staff_db):
    stale_admin = User(999, "ghost", ROLE_ADMIN, True, None)       # acts, but is not the target
    with pytest.raises(BusinessRuleError, match="last active Admin"):
        svc.set_user_active(staff_db, stale_admin, "admin", False)


def test_second_admin_can_be_disabled_by_the_first(staff_db, admin_user):
    svc.add_staff_user(staff_db, admin_user, "boss2", "Boss12345", ROLE_ADMIN)
    assert svc.set_user_active(staff_db, admin_user, "boss2", False).is_active is False


def test_unknown_user_is_refused(staff_db, admin_user):
    with pytest.raises(NotFoundError):
        svc.set_user_active(staff_db, admin_user, "nobody", False)
    with pytest.raises(ValidationError):
        svc.set_user_active(staff_db, admin_user, "", False)


def test_guests_and_receptionists_cannot_use_admin_user_functions(
        staff_db, receptionist_user, guest_user):
    for who in (receptionist_user, guest_user, None):
        with pytest.raises(PermissionDenied):
            svc.add_staff_user(staff_db, who, "desk2", "Desk12345", ROLE_RECEPTIONIST)
        with pytest.raises(PermissionDenied):
            svc.set_user_active(staff_db, who, "reception", False)
        with pytest.raises(PermissionDenied):
            svc.list_staff(staff_db, who)


def test_list_staff_shows_staff_only(staff_db, admin_user, guest_user):
    names = [u.username for u in svc.list_staff(staff_db, admin_user)]
    assert names == ["admin", "reception"]


def test_audit_has_no_password(staff_db, admin_user):
    svc.add_staff_user(staff_db, admin_user, "desk2", "Desk12345", ROLE_RECEPTIONIST)
    svc.set_user_active(staff_db, admin_user, "desk2", False)
    rows = staff_db.execute("SELECT action, details FROM audit_log WHERE action LIKE 'USER_%'").fetchall()
    assert [r[0] for r in rows] == ["USER_ADDED", "USER_DISABLED"]
    assert "Desk12345" not in " ".join(r[1] for r in rows)
