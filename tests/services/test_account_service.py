import pytest

from app import messages
from app.errors import BusinessRuleError, PermissionDenied, ValidationError
from app.repositories import audit_repository, guest_repository, user_repository
from app.services import account_service, auth_service


def sign_up(db, **changes):
    values = dict(name="Neha Singh", phone="9000000001", email="neha@example.com",
                  username="neha_s", password="Guest12345")
    values.update(changes)
    return account_service.sign_up(db, **values)


def count(db, table):
    return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


# ---------- sign up (FR-01) ----------

def test_sign_up_creates_guest_and_login(db):
    user = sign_up(db)
    assert user.role == "GUEST"
    assert user.guest_id is not None
    assert count(db, "guests") == 1
    assert guest_repository.find_by_id(db, user.guest_id)["phone"] == "9000000001"


def test_sign_up_stores_clean_values_and_hashed_password(db):
    user = sign_up(db, name="  neha   singh ", username="NEHA_S", email="Neha@Example.COM")
    row = user_repository.find_by_id(db, user.id)
    assert row["username"] == "neha_s"
    assert "Guest12345" not in row["password_hash"]
    assert guest_repository.find_by_id(db, user.guest_id)["email"] == "neha@example.com"


def test_new_guest_can_log_in(db):
    from app.repositories import settings_repository
    settings_repository.set_setting(db, "max_login_attempts", "5", "now")
    sign_up(db)
    attempts = auth_service.new_login_attempts(db)
    assert auth_service.login(db, "neha_s", "Guest12345", attempts).role == "GUEST"


def test_username_taken_even_with_different_case(db, guest_user):
    with pytest.raises(BusinessRuleError) as error:
        sign_up(db, username="RAVI_K")
    assert error.value.message == messages.USERNAME_TAKEN
    assert count(db, "guests") == 1


def test_phone_that_already_has_a_login_is_refused(db, guest_user):
    with pytest.raises(BusinessRuleError) as error:
        sign_up(db, phone="9876543210")
    assert error.value.message == messages.PHONE_ALREADY_REGISTERED
    assert count(db, "users") == 1


def test_walk_in_guest_with_same_phone_is_linked_not_duplicated(db):
    walk_in = guest_repository.add_guest(db, "Walk In Guest", "9000000001", None, "now")
    user = sign_up(db)
    assert user.guest_id == walk_in
    assert count(db, "guests") == 1
    assert guest_repository.find_by_id(db, walk_in)["name"] == "Walk In Guest"


@pytest.mark.parametrize("field, value", [
    ("name", "R2"), ("phone", "98765"), ("phone", "+919000000001"), ("email", "not-an-email"),
    ("username", "ab"), ("username", "bad name"), ("password", "short1"),
    ("password", "onlyletters"), ("password", "12345678"), ("name", "' OR 1=1 --"),
])
def test_bad_input_is_refused_and_nothing_is_saved(db, field, value):
    with pytest.raises(ValidationError):
        sign_up(db, **{field: value})
    assert count(db, "guests") == 0
    assert count(db, "users") == 0


def test_signup_is_audited_without_password(db):
    sign_up(db)
    entry = audit_repository.list_entries(db)[0]
    assert entry["action"] == "SIGNUP"
    assert "Guest12345" not in str(tuple(entry))


def test_username_check_while_typing(db, guest_user):
    assert account_service.ensure_username_free(db, "New_Name") == "new_name"
    with pytest.raises(BusinessRuleError):
        account_service.ensure_username_free(db, "Ravi_K")
    with pytest.raises(ValidationError):
        account_service.ensure_username_free(db, "ab")


def test_phone_check_while_typing(db, guest_user):
    assert account_service.ensure_phone_free_for_signup(db, "9000000001") == "9000000001"
    with pytest.raises(BusinessRuleError):
        account_service.ensure_phone_free_for_signup(db, "9876543210")
    with pytest.raises(ValidationError):
        account_service.ensure_phone_free_for_signup(db, "98765")


def test_phone_of_walk_in_guest_without_login_is_allowed_while_typing(db):
    guest_repository.add_guest(db, "Walk In", "9000000002", None, "now")
    assert account_service.ensure_phone_free_for_signup(db, "9000000002") == "9000000002"


# ---------- own profile (FR-04) ----------

def test_guest_sees_own_profile(db, guest_user):
    profile = account_service.get_my_profile(db, guest_user)
    assert (profile.name, profile.phone, profile.loyalty_points) == ("Ravi Kumar", "9876543210", 0)


def test_guest_updates_own_profile(db, guest_user):
    profile = account_service.update_my_profile(db, guest_user, "Ravi K Sharma", "9876500000", "new@example.com")
    assert profile.name == "Ravi K Sharma"
    assert profile.phone == "9876500000"


def test_keeping_the_same_phone_is_allowed(db, guest_user):
    account_service.update_my_profile(db, guest_user, "Ravi Kumar", "9876543210", "other@example.com")


def test_cannot_take_a_phone_used_by_another_guest(db, guest_user, other_guest_user):
    with pytest.raises(BusinessRuleError) as error:
        account_service.update_my_profile(db, guest_user, "Ravi Kumar", "9123456780", "ravi@example.com")
    assert error.value.message == messages.PHONE_IN_USE


def test_bad_profile_values_are_refused(db, guest_user):
    with pytest.raises(ValidationError):
        account_service.update_my_profile(db, guest_user, "Ravi Kumar", "123", "ravi@example.com")
    assert account_service.get_my_profile(db, guest_user).phone == "9876543210"


def test_staff_have_no_guest_profile(db, admin_user, receptionist_user):
    for staff in (admin_user, receptionist_user):
        with pytest.raises(PermissionDenied):
            account_service.get_my_profile(db, staff)


def test_profile_needs_login(db):
    with pytest.raises(PermissionDenied):
        account_service.get_my_profile(db, None)


# ---------- change password (FR-05) ----------

def test_change_password_works_and_old_one_stops_working(db, guest_user):
    from app.repositories import settings_repository
    settings_repository.set_setting(db, "max_login_attempts", "5", "now")
    account_service.change_password(db, guest_user, "Guest12345", "NewPass9876")
    attempts = auth_service.new_login_attempts(db)
    assert auth_service.login(db, "ravi_k", "NewPass9876", attempts).id == guest_user.id
    with pytest.raises(BusinessRuleError):
        auth_service.login(db, "ravi_k", "Guest12345", attempts)


def test_staff_can_change_password_too(db, admin_user):
    account_service.change_password(db, admin_user, "AdminPass123", "NewAdmin456")


def test_wrong_old_password(db, guest_user):
    with pytest.raises(BusinessRuleError) as error:
        account_service.change_password(db, guest_user, "WrongOld123", "NewPass9876")
    assert error.value.message == messages.OLD_PASSWORD_WRONG


@pytest.mark.parametrize("new_password", ["short1", "onlyletters", "12345678", "a" * 65 + "1", ""])
def test_weak_new_password(db, guest_user, new_password):
    with pytest.raises(ValidationError):
        account_service.change_password(db, guest_user, "Guest12345", new_password)


def test_new_password_must_differ(db, guest_user):
    with pytest.raises(BusinessRuleError) as error:
        account_service.change_password(db, guest_user, "Guest12345", "Guest12345")
    assert error.value.message == messages.PASSWORD_SAME


def test_change_password_needs_login(db):
    with pytest.raises(PermissionDenied):
        account_service.change_password(db, None, "Guest12345", "NewPass9876")


def test_password_change_is_audited(db, guest_user):
    account_service.change_password(db, guest_user, "Guest12345", "NewPass9876")
    entry = audit_repository.list_entries(db)[0]
    assert entry["action"] == "PASSWORD_CHANGED"
    assert "NewPass9876" not in str(tuple(entry))
