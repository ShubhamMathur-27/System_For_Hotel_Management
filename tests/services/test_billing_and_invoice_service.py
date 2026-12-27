from datetime import date, time

import pytest

from app.errors import BusinessRuleError, NotFoundError, PermissionDenied, ValidationError
from app.models.bill import CheckoutRequest
from app.repositories import discount_repository
from app.services import (audit_service, billing_service, housekeeping_service, invoice_service,
                          stay_service)
from tests.services.helpers import go_to, make_booking, room_status, status_of

# Booking BK000001: room 1 (base Rs. 3000), nights Thu 5, Fri 6, Sat 7 March = Rs. 10,200, advance Rs. 500.
CHARGE = 1020000
ADVANCE = 50000


@pytest.fixture
def stay(booking_db, admin_user, guest_user, fake_clock):
    """Checked in on 5 March; the clock is moved to check-out day, 8 March 11:00."""
    booking = make_booking(booking_db, admin_user, guest_user.guest_id)
    go_to(fake_clock, 5)
    stay_service.check_in(booking_db, admin_user, booking.id)
    go_to(fake_clock, 8, 11, 0)
    return booking


def request(stay, **changes):
    values = dict(booking_id=stay.id, balance_method="CASH")
    values.update(changes)
    return CheckoutRequest(**values)


def checkout(db, user, req, tmp_path):
    return billing_service.check_out(db, user, req, invoice_folder=tmp_path)


def add_code(db, code="WELCOME10", percent=10, expiry="2026-12-31", limit=100):
    return discount_repository.add_code(db, code, percent, expiry, limit)


# ---------- the bill ----------

def test_plain_check_out(booking_db, admin_user, stay, tmp_path):
    result = checkout(booking_db, admin_user, request(stay), tmp_path)
    bill = result.bill
    assert bill.room_charge_paise == CHARGE and bill.late_charge_paise == 0
    assert bill.tax_paise == 122400 and bill.final_bill_paise == 1142400
    assert bill.balance_paise == 1142400 - ADVANCE
    assert bill.points_earned == 114
    assert result.booking.status == "CHECKED_OUT"
    row = booking_db.execute("SELECT * FROM bookings WHERE id = ?", (stay.id,)).fetchone()
    assert row["final_bill_paise"] == 1142400 and row["balance_payment_method"] == "CASH"
    assert row["checked_out_at"] == "2026-03-08 11:00:00" and row["points_earned"] == 114


def test_services_code_and_tax(booking_db, admin_user, stay, tmp_path):
    stay_service.add_service(booking_db, admin_user, stay.id, 1, 2)          # Breakfast 2 x 400 = 800
    stay_service.add_service(booking_db, admin_user, stay.id, 3, 1)          # Laundry 300
    add_code(booking_db)
    bill = checkout(booking_db, admin_user, request(stay, code_text="welcome10"), tmp_path).bill
    assert bill.services_total_paise == 110000
    assert bill.gross_paise == 1130000 and bill.code_discount_paise == 113000
    assert bill.final_bill_paise == 1139040 and bill.balance_paise == 1089040
    assert booking_db.execute("SELECT used_count FROM discount_codes").fetchone()[0] == 1


def test_ac09_late_check_out(booking_db, admin_user, stay, tmp_path):
    bill = checkout(booking_db, admin_user, request(stay, checkout_time=time(12, 1)), tmp_path).bill
    assert bill.late_charge_paise == 75000                                    # Rs. 750
    assert bill.gross_paise == CHARGE + 75000


def test_ac09_exactly_12_00_is_not_late(booking_db, admin_user, stay, tmp_path):
    assert checkout(booking_db, admin_user, request(stay, checkout_time=time(12, 0)), tmp_path).bill.late_charge_paise == 0


def test_clock_time_is_used_when_no_time_is_typed(booking_db, admin_user, stay, fake_clock, tmp_path):
    go_to(fake_clock, 8, 12, 30)
    assert checkout(booking_db, admin_user, request(stay), tmp_path).bill.late_charge_paise == 75000


def test_points_are_used_and_earned(booking_db, admin_user, stay, guest_user, tmp_path):
    booking_db.execute("UPDATE guests SET loyalty_points = 500 WHERE id = ?", (guest_user.guest_id,))
    bill = checkout(booking_db, admin_user, request(stay, points_used=100), tmp_path).bill
    assert bill.points_discount_paise == 10000 and bill.final_bill_paise == 1131200
    points = booking_db.execute("SELECT loyalty_points FROM guests WHERE id = ?", (guest_user.guest_id,)).fetchone()[0]
    assert points == 500 - 100 + 113


@pytest.mark.parametrize("points", [501, 10**9])
def test_more_points_than_owned_refused(booking_db, admin_user, stay, guest_user, tmp_path, points):
    booking_db.execute("UPDATE guests SET loyalty_points = 500 WHERE id = ?", (guest_user.guest_id,))
    with pytest.raises(ValidationError):
        checkout(booking_db, admin_user, request(stay, points_used=points), tmp_path)
    assert status_of(booking_db, stay.id) == "CHECKED_IN"


@pytest.mark.parametrize("points", [-1, "5", 1.5])
def test_bad_points_refused(booking_db, admin_user, stay, tmp_path, points):
    with pytest.raises(ValidationError):
        checkout(booking_db, admin_user, request(stay, points_used=points), tmp_path)


def test_max_points_usable(booking_db, admin_user, stay, guest_user):
    booking_db.execute("UPDATE guests SET loyalty_points = 500 WHERE id = ?", (guest_user.guest_id,))
    assert billing_service.max_points_usable(booking_db, admin_user, request(stay)) == 500
    booking_db.execute("UPDATE guests SET loyalty_points = 99999 WHERE id = ?", (guest_user.guest_id,))
    assert billing_service.max_points_usable(booking_db, admin_user, request(stay)) == CHARGE // 100


def test_negative_balance_is_a_refund_to_the_guest(booking_db, admin_user, stay, tmp_path):
    add_code(booking_db, "FREE100", 100)
    bill = checkout(booking_db, admin_user, request(stay, code_text="FREE100"), tmp_path).bill
    assert bill.final_bill_paise == 0 and bill.balance_paise == -ADVANCE


def test_preview_changes_nothing_and_matches_the_real_bill(booking_db, admin_user, stay, tmp_path):
    preview = billing_service.preview_bill(booking_db, admin_user, request(stay))
    assert status_of(booking_db, stay.id) == "CHECKED_IN"
    assert checkout(booking_db, admin_user, request(stay), tmp_path).bill == preview


def test_balance_payment_method_is_needed_and_checked(booking_db, admin_user, stay, tmp_path):
    for method in (None, "BITCOIN"):
        with pytest.raises(ValidationError):
            checkout(booking_db, admin_user, request(stay, balance_method=method), tmp_path)
    assert status_of(booking_db, stay.id) == "CHECKED_IN"


# ---------- discount code problems ----------

@pytest.mark.parametrize("text", ["NOPE", "' OR 1=1 --"])
def test_bad_code_stops_check_out(booking_db, admin_user, stay, tmp_path, text):
    with pytest.raises(BusinessRuleError):
        checkout(booking_db, admin_user, request(stay, code_text=text), tmp_path)
    assert status_of(booking_db, stay.id) == "CHECKED_IN"


def test_expired_and_used_up_codes_stop_check_out(booking_db, admin_user, stay, tmp_path):
    add_code(booking_db, "OLD5", 5, "2026-03-07")
    add_code(booking_db, "USED", 5, "2026-12-31", 1)
    booking_db.execute("UPDATE discount_codes SET used_count = 1 WHERE code = 'USED'")
    for text in ("OLD5", "USED"):
        with pytest.raises(BusinessRuleError):
            checkout(booking_db, admin_user, request(stay, code_text=text), tmp_path)


def test_a_code_expiring_today_works(booking_db, admin_user, stay, tmp_path):
    add_code(booking_db, "TODAY5", 5, "2026-03-08")
    assert checkout(booking_db, admin_user, request(stay, code_text="TODAY5"), tmp_path).bill.code_discount_paise > 0


# ---------- stay state rules ----------

def test_check_out_needs_a_checked_in_booking(booking_db, admin_user, guest_user, tmp_path):
    booking = make_booking(booking_db, admin_user, guest_user.guest_id)
    with pytest.raises(BusinessRuleError):
        checkout(booking_db, admin_user, request(booking), tmp_path)


def test_check_out_twice_refused(booking_db, admin_user, stay, tmp_path):
    checkout(booking_db, admin_user, request(stay), tmp_path)
    with pytest.raises(BusinessRuleError):
        checkout(booking_db, admin_user, request(stay), tmp_path)


def test_early_check_out_leaves_a_note_and_changes_no_money(booking_db, admin_user, stay, fake_clock, tmp_path):
    go_to(fake_clock, 7, 9, 0)
    result = checkout(booking_db, admin_user, request(stay), tmp_path)
    note = booking_db.execute("SELECT early_checkout_note FROM bookings").fetchone()[0]
    assert "2026-03-07" in note and "2026-03-08" in note
    assert result.bill.room_charge_paise == CHARGE


def test_staying_past_the_booked_date_needs_an_extension_first(booking_db, admin_user, stay, fake_clock, tmp_path):
    go_to(fake_clock, 9, 11, 0)
    with pytest.raises(BusinessRuleError):
        checkout(booking_db, admin_user, request(stay), tmp_path)
    stay_service.extend_stay(booking_db, admin_user, stay.id, date(2026, 3, 10))
    assert checkout(booking_db, admin_user, request(stay), tmp_path).booking.status == "CHECKED_OUT"


def test_room_needs_cleaning_afterwards_then_can_be_used_again(booking_db, admin_user, stay, guest_user, fake_clock, tmp_path):
    checkout(booking_db, admin_user, request(stay), tmp_path)
    assert room_status(booking_db, 1) == "Needs Cleaning"
    housekeeping_service.mark_cleaned(booking_db, admin_user, 1)
    go_to(fake_clock, 9)
    again = make_booking(booking_db, admin_user, guest_user.guest_id, date(2026, 3, 9), date(2026, 3, 11))
    assert stay_service.check_in(booking_db, admin_user, again.id).status == "CHECKED_IN"


def test_permissions_and_unknown_booking(booking_db, admin_user, guest_user, stay, tmp_path):
    with pytest.raises(PermissionDenied):
        checkout(booking_db, guest_user, request(stay), tmp_path)
    with pytest.raises(NotFoundError):
        checkout(booking_db, admin_user, CheckoutRequest(9999, balance_method="CASH"), tmp_path)


# ---------- AC-10: a failure halfway changes nothing ----------

def test_ac10_failure_in_the_middle_rolls_everything_back(booking_db, admin_user, stay, guest_user, monkeypatch, tmp_path):
    add_code(booking_db)
    booking_db.execute("UPDATE guests SET loyalty_points = 500 WHERE id = ?", (guest_user.guest_id,))

    def explode(*args, **kwargs):
        raise RuntimeError("forced failure")
    monkeypatch.setattr(audit_service, "log_action", explode)
    with pytest.raises(RuntimeError):
        checkout(booking_db, admin_user, request(stay, code_text="WELCOME10", points_used=50), tmp_path)
    monkeypatch.undo()
    row = booking_db.execute("SELECT * FROM bookings WHERE id = ?", (stay.id,)).fetchone()
    assert row["status"] == "CHECKED_IN" and row["final_bill_paise"] is None and row["checked_out_at"] is None
    assert room_status(booking_db, 1) == "Occupied"
    assert booking_db.execute("SELECT used_count FROM discount_codes").fetchone()[0] == 0
    assert booking_db.execute("SELECT loyalty_points FROM guests WHERE id = ?", (guest_user.guest_id,)).fetchone()[0] == 500
    assert list(tmp_path.iterdir()) == []


# ---------- invoice (FR-31..33) ----------

def test_invoice_is_saved_as_a_text_file(booking_db, admin_user, stay, tmp_path):
    stay_service.add_service(booking_db, admin_user, stay.id, 1, 2)
    add_code(booking_db)
    result = checkout(booking_db, admin_user, request(stay, code_text="WELCOME10"), tmp_path)
    assert result.invoice_path == tmp_path / "BK000001.txt"
    text = result.invoice_path.read_text(encoding="utf-8")
    for expected in ("BK000001", "Ravi Kumar", "Grand Delhi Palace", "101", "2026-03-05", "2026-03-08",
                     "Breakfast", "WELCOME10", "Final bill", "Balance"):
        assert expected in text, expected


def test_invoice_numbers_match_the_bill(booking_db, admin_user, stay, tmp_path):
    result = checkout(booking_db, admin_user, request(stay), tmp_path)
    text = invoice_service.get_invoice_text(booking_db, admin_user, stay.id)
    assert "Rs. 10,200.00" in text and "Rs. 1,224.00" in text and "Rs. 11,424.00" in text
    assert "Rs. 500.00" in text and "Rs. 10,924.00" in text
    assert "114" in text                                       # points earned
    assert result.invoice_path.read_text(encoding="utf-8") == text + "\n"


def test_invoice_shows_refund_when_balance_is_negative(booking_db, admin_user, stay, tmp_path):
    add_code(booking_db, "FREE100", 100)
    checkout(booking_db, admin_user, request(stay, code_text="FREE100"), tmp_path)
    assert "Return to guest" in invoice_service.get_invoice_text(booking_db, admin_user, stay.id)


def test_a_file_problem_does_not_undo_the_check_out(booking_db, admin_user, stay, tmp_path):
    blocked = tmp_path / "not_a_folder"
    blocked.write_text("x")
    result = checkout(booking_db, admin_user, request(stay), blocked)
    assert result.invoice_path is None and result.booking.status == "CHECKED_OUT"


def test_guest_reads_own_invoice_only(booking_db, admin_user, guest_user, other_guest_user, stay, tmp_path):
    checkout(booking_db, admin_user, request(stay), tmp_path)
    assert "BK000001" in invoice_service.get_invoice_text(booking_db, guest_user, stay.id)
    with pytest.raises(PermissionDenied):
        invoice_service.get_invoice_text(booking_db, other_guest_user, stay.id)


def test_no_invoice_before_check_out(booking_db, admin_user, stay):
    with pytest.raises(BusinessRuleError):
        invoice_service.get_invoice_text(booking_db, admin_user, stay.id)
    with pytest.raises(NotFoundError):
        invoice_service.get_invoice_text(booking_db, admin_user, 9999)


def test_my_invoices_list(booking_db, admin_user, guest_user, other_guest_user, stay, tmp_path):
    assert invoice_service.list_my_invoices(booking_db, guest_user) == []
    checkout(booking_db, admin_user, request(stay), tmp_path)
    assert [b.id for b in invoice_service.list_my_invoices(booking_db, guest_user)] == [stay.id]
    assert invoice_service.list_my_invoices(booking_db, other_guest_user) == []
    with pytest.raises(PermissionDenied):
        invoice_service.list_my_invoices(booking_db, admin_user)
