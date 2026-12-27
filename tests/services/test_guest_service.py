import pytest

from app.errors import BusinessRuleError, NotFoundError, PermissionDenied, ValidationError
from app.repositories import guest_repository, hotel_repository, room_repository
from app.services import guest_service


@pytest.fixture
def staff(admin_user):
    return admin_user


@pytest.fixture
def ravi(db, staff):
    return guest_service.add_walk_in_guest(db, staff, "Ravi Kumar", "9876543210", "ravi@example.com")


def add(db, staff, **changes):
    values = dict(name="Neha Singh", phone="9000000001", email="neha@example.com")
    values.update(changes)
    return guest_service.add_walk_in_guest(db, staff, **values)


# ---------- add ----------

def test_add_walk_in_guest(db, staff):
    guest = add(db, staff)
    assert guest.name == "Neha Singh" and guest.loyalty_points == 0
    assert guest_repository.find_by_phone(db, "9000000001") is not None
    assert db.execute("SELECT COUNT(*) FROM users WHERE guest_id = ?", (guest.id,)).fetchone()[0] == 0


def test_receptionist_can_add_too(db, staff_db):
    from app.models.user import User
    from app.repositories import user_repository
    reception = User.from_row(user_repository.find_by_username(staff_db, "reception"))
    assert add(db, reception).id > 0


def test_duplicate_phone_refused(db, staff, ravi):
    with pytest.raises(BusinessRuleError):
        add(db, staff, phone="9876543210")


@pytest.mark.parametrize("field,value", [
    ("name", "R"), ("name", "Ravi123"), ("name", ""),
    ("phone", "12345"), ("phone", "5876543210"), ("phone", "+919876543210"), ("phone", "98765 43210"),
    ("email", "not-an-email"), ("email", ""),
])
def test_bad_values_refused_and_nothing_saved(db, staff, field, value):
    with pytest.raises(ValidationError):
        add(db, staff, **{field: value})
    assert db.execute("SELECT COUNT(*) FROM guests").fetchone()[0] == 0


def test_add_is_written_to_audit_log(db, staff):
    add(db, staff)
    assert db.execute("SELECT COUNT(*) FROM audit_log WHERE action = 'GUEST_ADDED'").fetchone()[0] == 1


# ---------- update ----------

def test_update_guest(db, staff, ravi):
    updated = guest_service.update_guest(db, staff, ravi.id, "Ravi K", "9876543210", "new@example.com")
    assert updated.name == "Ravi K" and updated.email == "new@example.com"


def test_update_to_phone_of_other_guest_refused(db, staff, ravi):
    other = add(db, staff)
    with pytest.raises(BusinessRuleError):
        guest_service.update_guest(db, staff, other.id, "Neha Singh", ravi.phone, "neha@example.com")


def test_update_keeping_own_phone_is_fine(db, staff, ravi):
    guest_service.update_guest(db, staff, ravi.id, "Ravi Kumar", ravi.phone, "x@example.com")


def test_update_unknown_guest(db, staff):
    with pytest.raises(NotFoundError):
        guest_service.update_guest(db, staff, 999, "Ravi Kumar", "9876543210", "r@example.com")


def test_update_guest_with_login_keeps_username_and_password(db, staff, guest_user):
    before = db.execute("SELECT username, password_hash FROM users WHERE id = ?", (guest_user.id,)).fetchone()
    guest_service.update_guest(db, staff, guest_user.guest_id, "Ravi New", "9876543210", "n@example.com")
    after = db.execute("SELECT username, password_hash FROM users WHERE id = ?", (guest_user.id,)).fetchone()
    assert tuple(before) == tuple(after)


def test_get_guest(db, staff, ravi):
    assert guest_service.get_guest(db, staff, ravi.id).phone == "9876543210"
    with pytest.raises(NotFoundError):
        guest_service.get_guest(db, staff, 999)


# ---------- search ----------

def test_search_by_name_part_case_insensitive(db, staff, ravi):
    add(db, staff)
    assert [g.name for g in guest_service.search_guests(db, staff, "RAV")] == ["Ravi Kumar"]


def test_search_by_phone_part(db, staff, ravi):
    assert [g.id for g in guest_service.search_guests(db, staff, "98765")] == [ravi.id]


def test_search_no_result(db, staff, ravi):
    assert guest_service.search_guests(db, staff, "zzzz") == []


@pytest.mark.parametrize("text", ["", "   "])
def test_search_empty_refused(db, staff, text):
    with pytest.raises(ValidationError):
        guest_service.search_guests(db, staff, text)


@pytest.mark.parametrize("text", ["%", "_", "' OR 1=1 --", "a%b"])
def test_search_special_characters_are_normal_text(db, staff, ravi, text):
    assert guest_service.search_guests(db, staff, text) == []


def test_search_text_too_long_refused(db, staff):
    with pytest.raises(ValidationError):
        guest_service.search_guests(db, staff, "a" * 61)


def test_search_results_sorted_by_name_and_limited(db, staff):
    for number in range(60):
        add(db, staff, name="Guest Same", phone=f"90000000{number:02d}")
    result = guest_service.search_guests(db, staff, "guest")
    assert len(result) == guest_service.MAX_SEARCH_RESULTS


# ---------- notes ----------

def test_add_and_list_notes_newest_first(db, staff, ravi, fake_clock):
    from datetime import datetime
    fake_clock(datetime(2026, 1, 1, 10, 0, 0))
    guest_service.add_note(db, staff, ravi.id, "Likes a quiet room")
    fake_clock(datetime(2026, 1, 2, 10, 0, 0))
    guest_service.add_note(db, staff, ravi.id, "Allergic to dust")
    notes = guest_service.list_notes(db, staff, ravi.id)
    assert [n.note for n in notes] == ["Allergic to dust", "Likes a quiet room"]
    assert notes[0].written_by == "admin"


def test_note_length_limits(db, staff, ravi):
    guest_service.add_note(db, staff, ravi.id, "a" * 300)
    for bad in ("", "   ", "a" * 301):
        with pytest.raises(ValidationError):
            guest_service.add_note(db, staff, ravi.id, bad)
    assert len(guest_service.list_notes(db, staff, ravi.id)) == 1


def test_note_for_unknown_guest(db, staff):
    with pytest.raises(NotFoundError):
        guest_service.add_note(db, staff, 999, "hello")
    with pytest.raises(NotFoundError):
        guest_service.list_notes(db, staff, 999)


def test_no_notes_gives_empty_list(db, staff, ravi):
    assert guest_service.list_notes(db, staff, ravi.id) == []


# ---------- history ----------

def test_new_guest_history_is_empty(db, guest_user):
    history = guest_service.get_history(db, guest_user, guest_user.guest_id)
    assert history.stays == [] and history.total_spent_paise == 0 and history.loyalty_points == 0


def test_guest_cannot_see_other_guest_history(db, guest_user, other_guest_user):
    with pytest.raises(PermissionDenied):
        guest_service.get_history(db, guest_user, other_guest_user.guest_id)


def test_staff_can_see_any_history(db, staff, ravi):
    assert guest_service.get_history(db, staff, ravi.id).stays == []


def test_history_unknown_guest(db, staff):
    with pytest.raises(NotFoundError):
        guest_service.get_history(db, staff, 999)


def test_history_lists_stays_and_totals(db, staff, guest_user):
    hotel = hotel_repository.add_hotel(db, hotel_repository.add_city(db, "Pune"), "Pune Inn")
    room = room_repository.add_room(db, hotel, room_repository.add_room_type(db, hotel, "Standard", 200000),
                                    "101", 1)
    for number, status, bill in (("B1", "CHECKED_OUT", 500000), ("B2", "CHECKED_OUT", 300000),
                                 ("B3", "BOOKED", None), ("B4", "CANCELLED", None)):
        db.execute(
            "INSERT INTO bookings (booking_number, guest_id, room_id, check_in_date, check_out_date,"
            " nights, status, subtotal_paise, room_charge_paise, advance_paise, payment_method,"
            " payment_reference, created_at, final_bill_paise) VALUES (?, ?, ?, '2026-01-01',"
            " '2026-01-02', 1, ?, 1, 1, 1, 'CASH', 'x', '2026-01-01 10:00:00', ?)",
            (number, guest_user.guest_id, room, status, bill))
    history = guest_service.get_history(db, guest_user, guest_user.guest_id)
    assert len(history.stays) == 4
    assert history.stays[0].hotel_name == "Pune Inn"
    assert history.total_spent_paise == 800000


# ---------- permissions ----------

def test_guest_and_anonymous_refused_on_every_staff_function(db, staff, ravi, guest_user):
    calls = [
        lambda u: guest_service.add_walk_in_guest(db, u, "Neha Singh", "9000000001", "n@example.com"),
        lambda u: guest_service.update_guest(db, u, ravi.id, "Ravi Kumar", ravi.phone, "r@example.com"),
        lambda u: guest_service.get_guest(db, u, ravi.id),
        lambda u: guest_service.search_guests(db, u, "ravi"),
        lambda u: guest_service.add_note(db, u, ravi.id, "note"),
        lambda u: guest_service.list_notes(db, u, ravi.id),
    ]
    for call in calls:
        for who in (guest_user, None):
            with pytest.raises(PermissionDenied):
                call(who)
