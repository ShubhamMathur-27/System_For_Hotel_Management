from datetime import date

import pytest

from app.errors import NotFoundError, PermissionDenied
from app.models.bill import CheckoutRequest
from app.services import billing_service, booking_service, report_service, stay_service
from tests.services.helpers import go_to, make_booking

MARCH = date(2026, 3, 1)
HOTEL = 1           # rooms 1-8 in the test database


def occupancy(db, user, month=MARCH, hotel=HOTEL):
    return report_service.occupancy_report(db, user, hotel, month)


def test_empty_month_is_zero_percent(booking_db, admin_user):
    report = occupancy(booking_db, admin_user)
    assert (report.rooms, report.days, report.room_nights, report.percent_tenths) == (8, 31, 0, 0)
    assert report.hotel_name


def test_known_bookings_give_a_known_percent(booking_db, admin_user, guest_user):
    make_booking(booking_db, admin_user, guest_user.guest_id)                 # 5 -> 8 March, room 1
    make_booking(booking_db, admin_user, guest_user.guest_id, room=2)         # 3 more nights
    report = occupancy(booking_db, admin_user)
    assert report.room_nights == 6 and report.percent_tenths == 24            # 6 / 248 = 2.4 %


def test_full_month_is_hundred_percent(booking_db, admin_user, guest_user):
    booking_db.execute("DELETE FROM rooms WHERE hotel_id = 1 AND id > 1")     # a one-room hotel
    booking_db.execute("DELETE FROM rooms WHERE hotel_id = 1 AND id = 1")
    booking_db.execute("INSERT INTO rooms (id, hotel_id, room_type_id, room_number, floor) "
                       "SELECT 1, 1, id, 'X1', 1 FROM room_types WHERE hotel_id = 1 LIMIT 1")
    make_booking(booking_db, admin_user, guest_user.guest_id, date(2026, 3, 1),
                 date(2026, 3, 16), room=1, advance=50000)
    make_booking(booking_db, admin_user, guest_user.guest_id, date(2026, 3, 16),
                 date(2026, 4, 1), room=1, advance=50000)
    report = occupancy(booking_db, admin_user)
    assert report.rooms == 1 and report.room_nights == 31 and report.percent_tenths == 1000


def test_stay_crossing_months_counts_only_inside_nights(booking_db, admin_user, guest_user):
    make_booking(booking_db, admin_user, guest_user.guest_id, date(2026, 3, 30), date(2026, 4, 3))
    assert occupancy(booking_db, admin_user).room_nights == 2
    assert occupancy(booking_db, admin_user, date(2026, 4, 1)).room_nights == 2
    assert occupancy(booking_db, admin_user, date(2026, 2, 1)).room_nights == 0


def test_cancelled_bookings_are_not_occupancy(booking_db, admin_user, guest_user):
    booking = make_booking(booking_db, admin_user, guest_user.guest_id)
    booking_service.cancel_booking(booking_db, admin_user, booking.id)
    assert occupancy(booking_db, admin_user).room_nights == 0


def test_february_and_leap_year(booking_db, admin_user):
    assert occupancy(booking_db, admin_user, date(2026, 2, 1)).days == 28
    assert occupancy(booking_db, admin_user, date(2028, 2, 1)).days == 29


def test_other_hotel_is_not_counted(booking_db, admin_user, guest_user):
    make_booking(booking_db, admin_user, guest_user.guest_id)
    assert occupancy(booking_db, admin_user, hotel=2).room_nights == 0


def test_maintenance_rooms_still_count_as_available(booking_db, admin_user):
    booking_db.execute("UPDATE rooms SET status = 'Under Maintenance' WHERE id = 1")
    assert occupancy(booking_db, admin_user).rooms == 8


def test_unknown_hotel(booking_db, admin_user):
    with pytest.raises(NotFoundError):
        occupancy(booking_db, admin_user, hotel=9999)


# ---------- revenue ----------

@pytest.fixture
def stay(booking_db, admin_user, guest_user, fake_clock):
    booking = make_booking(booking_db, admin_user, guest_user.guest_id)
    go_to(fake_clock, 5)
    stay_service.check_in(booking_db, admin_user, booking.id)
    go_to(fake_clock, 8, 11, 0)
    return booking


def test_revenue_of_an_empty_month_is_zero(booking_db, admin_user):
    report = report_service.revenue_report(booking_db, admin_user, MARCH)
    assert report.total_paise == 0 and report.checkouts == 0


def test_revenue_of_one_plain_stay(booking_db, admin_user, stay, tmp_path):
    billing_service.check_out(booking_db, admin_user, CheckoutRequest(
        booking_id=stay.id, balance_method="CASH"), invoice_folder=tmp_path)
    report = report_service.revenue_report(booking_db, admin_user, MARCH)
    assert report.room_paise == 1020000 and report.tax_paise == 122400
    assert report.services_paise == 0 and report.discounts_paise == 0
    assert report.total_paise == 1142400 and report.checkouts == 1
    assert report_service.revenue_report(booking_db, admin_user, date(2026, 4, 1)).total_paise == 0


def test_revenue_with_services_and_a_discount_code(booking_db, admin_user, stay, tmp_path):
    from app.repositories import discount_repository
    stay_service.add_service(booking_db, admin_user, stay.id, 1, 2)
    stay_service.add_service(booking_db, admin_user, stay.id, 3, 1)
    discount_repository.add_code(booking_db, "WELCOME10", 10, "2026-12-31", 100)
    billing_service.check_out(booking_db, admin_user, CheckoutRequest(
        booking_id=stay.id, balance_method="CASH", code_text="WELCOME10"), invoice_folder=tmp_path)
    report = report_service.revenue_report(booking_db, admin_user, MARCH)
    assert report.services_paise == 110000 and report.discounts_paise == 113000
    assert report.tax_paise == 122040 and report.total_paise == 1139040     # = the final bill


def test_points_discount_is_counted_as_a_discount(booking_db, admin_user, stay, guest_user, tmp_path):
    booking_db.execute("UPDATE guests SET loyalty_points = 100 WHERE id = ?", (guest_user.guest_id,))
    result = billing_service.check_out(booking_db, admin_user, CheckoutRequest(
        booking_id=stay.id, balance_method="CASH", points_used=100), invoice_folder=tmp_path)
    report = report_service.revenue_report(booking_db, admin_user, MARCH)
    assert report.discounts_paise == result.bill.points_discount_paise > 0
    assert report.total_paise == result.bill.final_bill_paise


def test_cancellation_income_is_advance_minus_refund(booking_db, admin_user, guest_user):
    booking = make_booking(booking_db, admin_user, guest_user.guest_id)
    booking_service.cancel_booking(booking_db, admin_user, booking.id)
    row = booking_db.execute("SELECT advance_paise, refund_paise FROM bookings").fetchone()
    report = report_service.revenue_report(booking_db, admin_user, MARCH)
    assert report.cancellation_paise == row[0] - row[1]
    assert report.total_paise == row[0] - row[1] and report.checkouts == 0


def test_only_admin_may_read_reports(booking_db, admin_user, receptionist_user, guest_user):
    for user in (receptionist_user, guest_user, None):
        with pytest.raises(PermissionDenied):
            occupancy(booking_db, user)
        with pytest.raises(PermissionDenied):
            report_service.revenue_report(booking_db, user, MARCH)
