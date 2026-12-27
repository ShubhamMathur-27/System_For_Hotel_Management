import pytest

from app import messages
from app.errors import BusinessRuleError, ValidationError
from app.repositories import audit_repository, settings_repository
from app.services import audit_service, auth_service


@pytest.fixture(autouse=True)
def login_limit_setting(db):
    settings_repository.set_setting(db, "max_login_attempts", "5", "now")


def attempts(db):
    return auth_service.new_login_attempts(db)


def test_login_success_returns_user_with_role(db, guest_user):
    user = auth_service.login(db, "ravi_k", "Guest12345", attempts(db))
    assert user.id == guest_user.id
    assert user.role == "GUEST"
    assert user.guest_id == guest_user.guest_id


def test_staff_roles_load(db, admin_user, receptionist_user):
    assert auth_service.login(db, "admin", "AdminPass123", attempts(db)).role == "ADMIN"
    assert auth_service.login(db, "reception", "DeskPass123", attempts(db)).role == "RECEPTIONIST"


def test_username_is_not_case_sensitive(db, guest_user):
    assert auth_service.login(db, "RAVI_K", "Guest12345", attempts(db)).id == guest_user.id


def test_wrong_password_and_unknown_user_give_same_message(db, guest_user):
    with pytest.raises(BusinessRuleError) as wrong_password:
        auth_service.login(db, "ravi_k", "WrongPass1", attempts(db))
    with pytest.raises(BusinessRuleError) as unknown_user:
        auth_service.login(db, "nobody_here", "WrongPass1", attempts(db))
    assert wrong_password.value.message == unknown_user.value.message == messages.LOGIN_FAILED


def test_password_is_case_sensitive(db, guest_user):
    with pytest.raises(BusinessRuleError):
        auth_service.login(db, "ravi_k", "guest12345", attempts(db))


def test_disabled_user_cannot_log_in(db, guest_user):
    db.execute("UPDATE users SET is_active = 0 WHERE id = ?", (guest_user.id,))
    with pytest.raises(BusinessRuleError) as error:
        auth_service.login(db, "ravi_k", "Guest12345", attempts(db))
    assert error.value.message == messages.LOGIN_DISABLED


def test_disabled_user_with_wrong_password_does_not_learn_it_is_disabled(db, guest_user):
    db.execute("UPDATE users SET is_active = 0 WHERE id = ?", (guest_user.id,))
    with pytest.raises(BusinessRuleError) as error:
        auth_service.login(db, "ravi_k", "WrongPass1", attempts(db))
    assert error.value.message == messages.LOGIN_FAILED


def test_five_wrong_attempts_lock_the_screen(db, guest_user):
    counter = attempts(db)
    for _ in range(4):
        with pytest.raises(BusinessRuleError):
            auth_service.login(db, "ravi_k", "WrongPass1", counter)
        assert counter.is_locked is False
    with pytest.raises(BusinessRuleError):
        auth_service.login(db, "ravi_k", "WrongPass1", counter)
    assert counter.is_locked is True


def test_a_new_visit_starts_from_zero(db, guest_user):
    first = attempts(db)
    for _ in range(5):
        with pytest.raises(BusinessRuleError):
            auth_service.login(db, "ravi_k", "WrongPass1", first)
    assert attempts(db).is_locked is False


@pytest.mark.parametrize("username, password", [("", "Guest12345"), ("   ", "Guest12345"), ("ravi_k", "")])
def test_empty_fields_are_refused_and_not_counted(db, guest_user, username, password):
    counter = attempts(db)
    with pytest.raises(ValidationError):
        auth_service.login(db, username, password, counter)
    assert counter.failures == 0


def test_sql_text_as_username_just_fails_to_log_in(db, guest_user):
    with pytest.raises(BusinessRuleError) as error:
        auth_service.login(db, "' OR 1=1 --", "' OR 1=1 --", attempts(db))
    assert error.value.message == messages.LOGIN_FAILED


def test_login_and_logout_are_audited(db, guest_user):
    user = auth_service.login(db, "ravi_k", "Guest12345", attempts(db))
    auth_service.logout(db, user)
    actions = [row["action"] for row in audit_repository.list_entries(db)]
    assert actions[:2] == ["LOGOUT", "LOGIN"]


def test_failed_login_is_audited_without_the_password(db, guest_user):
    with pytest.raises(BusinessRuleError):
        auth_service.login(db, "ravi_k", "SuperSecret999", attempts(db))
    entry = audit_repository.list_entries(db)[0]
    assert entry["action"] == "LOGIN_FAILED"
    assert "SuperSecret999" not in str(tuple(entry))


def test_no_audit_entry_ever_contains_a_password(db, guest_user):
    auth_service.login(db, "ravi_k", "Guest12345", attempts(db))
    for entry in audit_repository.list_entries(db):
        assert "Guest12345" not in str(tuple(entry))
