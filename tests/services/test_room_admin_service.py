from datetime import date

import pytest

from app.errors import BusinessRuleError, NotFoundError, PermissionDenied, ValidationError
from app.repositories import booking_repository
from app.rules import setting_rules
from app.services import pricing_service, room_admin_service as svc
from tests.services.helpers import make_booking


def standard_type_id(db, hotel_id=1):
    return db.execute("SELECT id FROM room_types WHERE hotel_id = ? AND name = 'Standard'",
                      (hotel_id,)).fetchone()[0]


def test_add_room_type_and_room(booking_db, admin_user):
    type_id = svc.add_room_type(booking_db, admin_user, 1, "Family Suite", 900000)
    room_id = svc.add_room(booking_db, admin_user, 1, type_id, "901", 9)
    rooms = {r.room_number: r for r in svc.list_rooms(booking_db, admin_user, 1)}
    assert rooms["901"].room_type == "Family Suite" and rooms["901"].status == "Available"
    assert room_id == rooms["901"].id


@pytest.mark.parametrize("name, price", [
    ("", 100000), ("A", 100000), ("standard", 100000), ("Bad;Name!", 100000),
    ("Villa", 0), ("Villa", -5), ("Villa", "1000"), ("Villa", None), ("Villa", True),
    ("Villa", setting_rules.MAX_PRICE_PAISE + 1)])
def test_bad_room_type_is_refused(booking_db, admin_user, name, price):
    before = len(svc.list_room_types(booking_db, admin_user, 1))
    with pytest.raises((ValidationError, BusinessRuleError)):
        svc.add_room_type(booking_db, admin_user, 1, name, price)
    assert len(svc.list_room_types(booking_db, admin_user, 1)) == before


def test_room_type_for_unknown_hotel_is_refused(booking_db, admin_user):
    with pytest.raises(NotFoundError):
        svc.add_room_type(booking_db, admin_user, 9999, "Villa", 100000)


def test_price_change_is_used_by_new_quotes_and_old_bookings_keep_their_charge(
        booking_db, admin_user, receptionist_user, guest_user):
    old_booking = make_booking(booking_db, receptionist_user, guest_user.guest_id, room=1)
    before = pricing_service.get_quote(booking_db, guest_user, 2, date(2026, 4, 6), date(2026, 4, 7))
    svc.change_room_type_price(booking_db, admin_user, standard_type_id(booking_db), 400000)
    after = pricing_service.get_quote(booking_db, guest_user, 2, date(2026, 4, 6), date(2026, 4, 7))
    assert after.price.room_charge_paise > before.price.room_charge_paise
    assert booking_repository.find_by_id(booking_db, old_booking.id)["room_charge_paise"] \
        == old_booking.room_charge_paise


def test_price_change_is_in_the_audit_log_with_old_and_new_price(booking_db, admin_user):
    svc.change_room_type_price(booking_db, admin_user, standard_type_id(booking_db), 400000)
    details = booking_db.execute("SELECT details FROM audit_log WHERE action = 'PRICE_CHANGED'").fetchone()[0]
    assert "300000 -> 400000" in details


@pytest.mark.parametrize("price", [0, -1, "abc", None, 1.5, setting_rules.MAX_PRICE_PAISE + 1])
def test_bad_new_price_is_refused(booking_db, admin_user, price):
    with pytest.raises(ValidationError):
        svc.change_room_type_price(booking_db, admin_user, standard_type_id(booking_db), price)
    assert booking_db.execute("SELECT base_price_paise FROM room_types WHERE id = ?",
                              (standard_type_id(booking_db),)).fetchone()[0] == 300000


def test_unknown_room_type_price_change_is_refused(booking_db, admin_user):
    with pytest.raises(NotFoundError):
        svc.change_room_type_price(booking_db, admin_user, 99999, 100000)


@pytest.mark.parametrize("number, floor, error", [
    ("", 3, ValidationError), ("a b", 3, ValidationError), ("x" * 11, 3, ValidationError),
    ("901", 0, ValidationError), ("901", 21, ValidationError), ("901", "3", ValidationError),
    ("901", None, ValidationError), ("101", 3, BusinessRuleError), ("1", 3, BusinessRuleError)])
def test_bad_room_values_are_refused(booking_db, admin_user, number, floor, error):
    first_number = svc.list_rooms(booking_db, admin_user, 1)[0].room_number
    number = first_number if number in ("101", "1") else number
    with pytest.raises(error):
        svc.add_room(booking_db, admin_user, 1, standard_type_id(booking_db), number, floor)


def test_room_type_of_another_hotel_is_refused(booking_db, admin_user):
    with pytest.raises(BusinessRuleError, match="does not belong"):
        svc.add_room(booking_db, admin_user, 1, standard_type_id(booking_db, 2), "901", 3)
    with pytest.raises(NotFoundError):
        svc.add_room(booking_db, admin_user, 1, 99999, "901", 3)


def test_same_room_number_is_fine_in_another_hotel(booking_db, admin_user):
    number = svc.list_rooms(booking_db, admin_user, 1)[0].room_number
    svc.add_room(booking_db, admin_user, 2, standard_type_id(booking_db, 2), number + "X", 3)
    svc.update_room(booking_db, admin_user, svc.list_rooms(booking_db, admin_user, 2)[0].id,
                    number, 4)


def test_update_room_changes_number_and_floor_but_not_to_a_used_number(booking_db, admin_user):
    first, second = svc.list_rooms(booking_db, admin_user, 1)[:2]
    svc.update_room(booking_db, admin_user, first.id, "A101", 7)
    changed = [r for r in svc.list_rooms(booking_db, admin_user, 1) if r.id == first.id][0]
    assert (changed.room_number, changed.floor) == ("A101", 7)
    svc.update_room(booking_db, admin_user, first.id, "A101", 8)              # own number is fine
    with pytest.raises(BusinessRuleError, match="already has a room"):
        svc.update_room(booking_db, admin_user, second.id, "a101", 3)
    with pytest.raises(NotFoundError):
        svc.update_room(booking_db, admin_user, 99999, "Z1", 3)


def test_room_under_maintenance_is_not_offered_and_comes_back(booking_db, admin_user):
    svc.set_maintenance(booking_db, admin_user, 1, True)
    free = booking_repository.find_free_rooms(booking_db, 1, "2026-04-06", "2026-04-07")
    assert 1 not in [row["id"] for row in free]
    svc.set_maintenance(booking_db, admin_user, 1, False)
    free = booking_repository.find_free_rooms(booking_db, 1, "2026-04-06", "2026-04-07")
    assert 1 in [row["id"] for row in free]


def test_occupied_room_cannot_go_under_maintenance(booking_db, admin_user):
    booking_db.execute("UPDATE rooms SET status = 'Occupied' WHERE id = 1")
    with pytest.raises(BusinessRuleError, match="occupied"):
        svc.set_maintenance(booking_db, admin_user, 1, True)


def test_maintenance_off_needs_maintenance_status(booking_db, admin_user):
    with pytest.raises(BusinessRuleError, match="not under maintenance"):
        svc.set_maintenance(booking_db, admin_user, 1, False)


def test_maintenance_returns_the_number_of_future_bookings(
        booking_db, admin_user, receptionist_user, guest_user):
    make_booking(booking_db, receptionist_user, guest_user.guest_id, room=1)
    assert svc.set_maintenance(booking_db, admin_user, 1, True) == 1
    assert svc.set_maintenance(booking_db, admin_user, 2, True) == 0


def test_only_admin_may_use_room_functions(booking_db, receptionist_user, guest_user):
    for who in (receptionist_user, guest_user, None):
        for call in (lambda: svc.add_room_type(booking_db, who, 1, "Villa", 100000),
                     lambda: svc.change_room_type_price(booking_db, who, 1, 100000),
                     lambda: svc.add_room(booking_db, who, 1, 1, "901", 3),
                     lambda: svc.update_room(booking_db, who, 1, "901", 3),
                     lambda: svc.set_maintenance(booking_db, who, 1, True),
                     lambda: svc.list_rooms(booking_db, who, 1),
                     lambda: svc.list_room_types(booking_db, who, 1)):
            with pytest.raises(PermissionDenied):
                call()
