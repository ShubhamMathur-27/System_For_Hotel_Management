from datetime import date

import pytest

from app.errors import NotFoundError, PermissionDenied, ValidationError
from app.models.booking import BookingRequest
from app.repositories import booking_repository
from app.services import availability_service, booking_service, pricing_service

HOTEL = 1
IN, OUT = date(2026, 3, 5), date(2026, 3, 8)


def free_ids(db, user, check_in=IN, check_out=OUT, hotel=HOTEL):
    return [r.id for r in availability_service.list_free_rooms(db, user, hotel, check_in, check_out)]


def book_room(db, user, room, check_in=IN, check_out=OUT):
    return booking_service.create_booking(db, user, BookingRequest(user.guest_id, room, check_in, check_out, 50000, "UPI"))


# ---------- free rooms ----------

def test_all_eight_rooms_free_at_first(booking_db, guest_user):
    assert free_ids(booking_db, guest_user) == [1, 2, 3, 4, 5, 6, 7, 8]


def test_booked_room_not_free_for_overlapping_dates(booking_db, guest_user):
    book_room(booking_db, guest_user, 1)
    assert 1 not in free_ids(booking_db, guest_user)
    assert 1 not in free_ids(booking_db, guest_user, date(2026, 3, 7), date(2026, 3, 9))
    assert 1 in free_ids(booking_db, guest_user, date(2026, 3, 8), date(2026, 3, 10))
    assert 1 in free_ids(booking_db, guest_user, date(2026, 3, 3), date(2026, 3, 5))


def test_maintenance_room_not_listed(booking_db, guest_user):
    booking_db.execute("UPDATE rooms SET status = 'Under Maintenance' WHERE id = 8")
    assert 8 not in free_ids(booking_db, guest_user)


def test_cancelled_booking_frees_room(booking_db, guest_user):
    booking = book_room(booking_db, guest_user, 1)
    booking_service.cancel_booking(booking_db, guest_user, booking.id)
    assert 1 in free_ids(booking_db, guest_user)


def test_free_rooms_only_of_asked_hotel_sorted_by_price(booking_db, guest_user):
    rooms = availability_service.list_free_rooms(booking_db, guest_user, 2, IN, OUT)
    prices = [r.price_paise for r in rooms]
    assert prices == sorted(prices) and len(rooms) == 8 and all(r.id > 8 for r in rooms)


def test_all_rooms_taken_gives_empty_list(booking_db, guest_user):
    booking_db.execute("UPDATE rooms SET status = 'Under Maintenance' WHERE hotel_id = 1")
    assert free_ids(booking_db, guest_user) == []


@pytest.mark.parametrize("check_in,check_out", [
    (date(2026, 2, 1), date(2026, 2, 3)), (date(2026, 3, 5), date(2026, 3, 5)),
    (date(2026, 3, 5), date(2026, 4, 20)),
])
def test_free_rooms_bad_dates_refused(booking_db, guest_user, check_in, check_out):
    with pytest.raises(ValidationError):
        free_ids(booking_db, guest_user, check_in, check_out)


def test_free_rooms_unknown_hotel_and_no_login(booking_db, guest_user):
    with pytest.raises(NotFoundError):
        free_ids(booking_db, guest_user, hotel=999)
    with pytest.raises(PermissionDenied):
        availability_service.list_free_rooms(booking_db, None, HOTEL, IN, OUT)


def test_sql_free_search_agrees_with_overlap_rule(booking_db, guest_user):
    """The SQL and the Python rule must never disagree (same booking, many date pairs)."""
    from app.rules.overlap_rules import stays_overlap
    book_room(booking_db, guest_user, 1, date(2026, 3, 10), date(2026, 3, 13))
    for start in range(7, 16):
        for length in (1, 2, 3, 5):
            new_in, new_out = date(2026, 3, start), date.fromordinal(date(2026, 3, start).toordinal() + length)
            rows = booking_repository.find_free_rooms(booking_db, HOTEL, new_in.isoformat(), new_out.isoformat())
            sql_free = 1 in [r["id"] for r in rows]
            assert sql_free == (not stays_overlap(new_in, new_out, date(2026, 3, 10), date(2026, 3, 13)))


# ---------- quote ----------

def test_quote_is_night_by_night(booking_db, guest_user):
    quote = pricing_service.get_quote(booking_db, guest_user, 1, IN, OUT)
    assert [n.price_paise for n in quote.price.nights] == [300000, 360000, 360000]
    assert quote.price.room_charge_paise == 1020000
    assert quote.minimum_advance_paise == 50000


def test_quote_long_stay_discount(booking_db, guest_user):
    quote = pricing_service.get_quote(booking_db, guest_user, 1, date(2026, 3, 2), date(2026, 3, 7))
    assert quote.price.room_charge_paise == 1404000       # AC-04: 14,040


def test_quote_uses_the_settings_table(booking_db, guest_user):
    booking_db.execute("UPDATE settings SET value = '50' WHERE key = 'weekend_percent'")
    quote = pricing_service.get_quote(booking_db, guest_user, 1, date(2026, 3, 6), date(2026, 3, 7))
    assert quote.price.room_charge_paise == 450000


def test_quote_uses_active_seasons(booking_db, guest_user):
    quote = pricing_service.get_quote(booking_db, guest_user, 1, date(2026, 12, 21), date(2026, 12, 22))
    assert quote.price.room_charge_paise == 390000
    quote = pricing_service.get_quote(booking_db, guest_user, 1, date(2026, 6, 15), date(2026, 6, 16))
    assert quote.price.room_charge_paise == 270000


def test_quote_errors(booking_db, guest_user):
    with pytest.raises(NotFoundError):
        pricing_service.get_quote(booking_db, guest_user, 9999, IN, OUT)
    with pytest.raises(ValidationError):
        pricing_service.get_quote(booking_db, guest_user, 1, OUT, IN)
    with pytest.raises(PermissionDenied):
        pricing_service.get_quote(booking_db, None, 1, IN, OUT)
