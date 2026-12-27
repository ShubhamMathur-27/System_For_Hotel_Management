import pytest

from app.errors import NotFoundError, PermissionDenied, ValidationError
from app.repositories import hotel_repository, room_repository
from app.services import hotel_service, room_service


@pytest.fixture
def world(db):
    """Two cities. Hotel A (Mumbai): 4 rooms. Hotel B (Mumbai): 1 room. Hotel C (Delhi) inactive."""
    mumbai = hotel_repository.add_city(db, "Mumbai")
    delhi = hotel_repository.add_city(db, "Delhi")
    a = hotel_repository.add_hotel(db, mumbai, "Alpha")
    b = hotel_repository.add_hotel(db, mumbai, "Beta")
    c = hotel_repository.add_hotel(db, delhi, "Gamma")
    db.execute("UPDATE hotels SET is_active = 0 WHERE id = ?", (c,))
    std = room_repository.add_room_type(db, a, "Standard", 200000)
    dlx = room_repository.add_room_type(db, a, "Deluxe", 300000)
    ste = room_repository.add_room_type(db, a, "Suite", 700000)
    room_repository.add_room(db, a, std, "101", 1)
    room_repository.add_room(db, a, std, "102", 1)
    room_repository.add_room(db, a, dlx, "201", 2)
    maintenance = room_repository.add_room(db, a, ste, "401", 4)
    db.execute("UPDATE rooms SET status = 'Under Maintenance' WHERE id = ?", (maintenance,))
    beta_std = room_repository.add_room_type(db, b, "Standard", 250000)
    room_repository.add_room(db, b, beta_std, "101", 1)
    return {"mumbai": mumbai, "delhi": delhi, "a": a, "b": b, "c": c}


def numbers(rooms):
    return [room.room_number for room in rooms]


# ---------- cities and hotels ----------

def test_list_cities_sorted(db, world, guest_user):
    assert [c.name for c in hotel_service.list_cities(db, guest_user)] == ["Delhi", "Mumbai"]


def test_list_hotels_shows_lowest_price_and_no_reviews(db, world, guest_user):
    hotels = hotel_service.list_hotels(db, guest_user, world["mumbai"])
    assert [h.name for h in hotels] == ["Alpha", "Beta"]
    assert hotels[0].lowest_price_paise == 200000
    assert hotels[1].lowest_price_paise == 250000
    assert hotels[0].average_rating is None
    assert hotels[0].review_count == 0


def test_inactive_hotel_is_hidden(db, world, guest_user):
    assert hotel_service.list_hotels(db, guest_user, world["delhi"]) == []


def test_unknown_city_is_refused(db, world, guest_user):
    with pytest.raises(NotFoundError):
        hotel_service.list_hotels(db, guest_user, 9999)


def test_rating_and_review_count_from_feedback(db, world, guest_user):
    room_id = db.execute("SELECT id FROM rooms WHERE hotel_id = ? LIMIT 1", (world["a"],)).fetchone()[0]
    guest_id = guest_user.guest_id
    for number, overall in (("B1", 4), ("B2", 5)):
        cursor = db.execute(
            "INSERT INTO bookings (booking_number, guest_id, room_id, check_in_date, check_out_date,"
            " nights, status, subtotal_paise, room_charge_paise, advance_paise, payment_method,"
            " payment_reference, created_at) VALUES (?, ?, ?, '2026-01-01', '2026-01-02', 1,"
            " 'CHECKED_OUT', 1, 1, 1, 'CASH', 'x', '2026-01-01 10:00:00')",
            (number, guest_id, room_id))
        db.execute("INSERT INTO feedback (booking_id, overall, cleanliness, created_at)"
                   " VALUES (?, ?, 3, '2026-01-02 10:00:00')", (cursor.lastrowid, overall))
    alpha = hotel_service.list_hotels(db, guest_user, world["mumbai"])[0]
    assert alpha.average_rating == 4.5
    assert alpha.review_count == 2


def test_hotel_functions_need_login(db, world):
    with pytest.raises(PermissionDenied):
        hotel_service.list_cities(db, None)
    with pytest.raises(PermissionDenied):
        hotel_service.list_hotels(db, None, world["mumbai"])


# ---------- room search ----------

def test_all_rooms_of_hotel_sorted_by_price(db, world, guest_user):
    rooms = room_service.search_rooms(db, guest_user, world["a"])
    assert numbers(rooms) == ["101", "102", "201", "401"]


def test_other_hotel_rooms_not_mixed(db, world, guest_user):
    rooms = room_service.search_rooms(db, guest_user, world["b"])
    assert numbers(rooms) == ["101"]
    assert rooms[0].price_paise == 250000


def test_sort_descending(db, world, guest_user):
    rooms = room_service.search_rooms(db, guest_user, world["a"], sort="desc")
    assert numbers(rooms) == ["401", "201", "101", "102"]


def test_filter_by_type(db, world, guest_user):
    rooms = room_service.search_rooms(db, guest_user, world["a"], room_type="Standard")
    assert numbers(rooms) == ["101", "102"]


def test_filter_by_min_and_max_price(db, world, guest_user):
    rooms = room_service.search_rooms(db, guest_user, world["a"], min_price_paise=250000)
    assert numbers(rooms) == ["201", "401"]
    rooms = room_service.search_rooms(db, guest_user, world["a"], max_price_paise=250000)
    assert numbers(rooms) == ["101", "102"]
    rooms = room_service.search_rooms(db, guest_user, world["a"],
                                      min_price_paise=300000, max_price_paise=300000)
    assert numbers(rooms) == ["201"]


def test_filter_by_floor_and_combination(db, world, guest_user):
    assert numbers(room_service.search_rooms(db, guest_user, world["a"], floor=2)) == ["201"]
    rooms = room_service.search_rooms(db, guest_user, world["a"], room_type="Standard", floor=2)
    assert rooms == []


def test_maintenance_room_is_listed_with_status(db, world, guest_user):
    rooms = room_service.search_rooms(db, guest_user, world["a"], room_type="Suite")
    assert rooms[0].status == "Under Maintenance"


def test_no_match_gives_empty_list(db, world, guest_user):
    assert room_service.search_rooms(db, guest_user, world["a"], floor=9) == []


def test_min_bigger_than_max_refused(db, world, guest_user):
    with pytest.raises(ValidationError):
        room_service.search_rooms(db, guest_user, world["a"],
                                  min_price_paise=500000, max_price_paise=100000)


def test_negative_price_refused(db, world, guest_user):
    with pytest.raises(ValidationError):
        room_service.search_rooms(db, guest_user, world["a"], min_price_paise=-1)


@pytest.mark.parametrize("floor", [0, 21, -1, "2", True])
def test_bad_floor_refused(db, world, guest_user, floor):
    with pytest.raises(ValidationError):
        room_service.search_rooms(db, guest_user, world["a"], floor=floor)


def test_bad_sort_refused(db, world, guest_user):
    with pytest.raises(ValidationError):
        room_service.search_rooms(db, guest_user, world["a"], sort="sideways")


def test_unknown_room_type_refused(db, world, guest_user):
    with pytest.raises(ValidationError):
        room_service.search_rooms(db, guest_user, world["a"], room_type="Castle")


def test_unknown_or_inactive_hotel_refused(db, world, guest_user):
    for hotel_id in (9999, world["c"]):
        with pytest.raises(NotFoundError):
            room_service.search_rooms(db, guest_user, hotel_id)


def test_room_types_of_hotel(db, world, guest_user):
    assert room_service.room_type_names(db, guest_user, world["a"]) == ["Standard", "Deluxe", "Suite"]


def test_room_search_needs_login(db, world):
    with pytest.raises(PermissionDenied):
        room_service.search_rooms(db, None, world["a"])


def test_staff_can_search(db, world, admin_user):
    assert len(room_service.search_rooms(db, admin_user, world["a"])) == 4
