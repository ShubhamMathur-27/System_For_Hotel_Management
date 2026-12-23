import pytest

from app.errors import PermissionDenied
from app.models.user import ROLE_ADMIN, ROLE_GUEST, ROLE_RECEPTIONIST, User
from app.rules import permission_rules as p


def make_user(role, guest_id=None):
    return User(1, "someone", role, True, guest_id)


# (area, guest allowed, receptionist allowed, admin allowed) - table from the BRD section 5
ACCESS_TABLE = [
    (p.AREA_OWN_ACCOUNT, True, True, True),
    (p.AREA_SEARCH, True, True, True),
    (p.AREA_BOOK_OWN, True, True, True),
    (p.AREA_BOOK_ANY, False, True, True),
    (p.AREA_FRONT_DESK, False, True, True),
    (p.AREA_ADMIN_SETUP, False, False, True),
    (p.AREA_REPORTS, False, False, True),
]


@pytest.mark.parametrize("area, guest_ok, desk_ok, admin_ok", ACCESS_TABLE)
def test_every_role_against_every_area(area, guest_ok, desk_ok, admin_ok):
    for role, allowed in ((ROLE_GUEST, guest_ok), (ROLE_RECEPTIONIST, desk_ok), (ROLE_ADMIN, admin_ok)):
        if allowed:
            assert p.require_area(make_user(role), area).role == role
        else:
            with pytest.raises(PermissionDenied):
                p.require_area(make_user(role), area)


@pytest.mark.parametrize("area", list(p.AREA_ROLES))
def test_nobody_logged_in_is_refused_everywhere(area):
    with pytest.raises(PermissionDenied):
        p.require_area(None, area)


def test_require_role():
    assert p.require_role(make_user(ROLE_ADMIN), (ROLE_ADMIN,)).role == ROLE_ADMIN
    with pytest.raises(PermissionDenied):
        p.require_role(make_user(ROLE_RECEPTIONIST), (ROLE_ADMIN,))


def test_guest_can_open_only_own_record():
    guest = make_user(ROLE_GUEST, guest_id=7)
    assert p.require_own_or_staff(guest, 7) is guest
    with pytest.raises(PermissionDenied) as error:
        p.require_own_or_staff(guest, 8)
    assert "own data" in error.value.message


def test_staff_can_open_any_record():
    assert p.require_own_or_staff(make_user(ROLE_RECEPTIONIST), 99)
    assert p.require_own_or_staff(make_user(ROLE_ADMIN), 99)


def test_own_or_staff_refuses_nobody():
    with pytest.raises(PermissionDenied):
        p.require_own_or_staff(None, 1)
