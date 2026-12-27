"""Check-out and the final bill (BRL-11 to BRL-14, BRL-16)."""
import sqlite3
from dataclasses import dataclass, replace
from pathlib import Path

from app import messages
from app.database.connection import transaction
from app.errors import BusinessRuleError
from app.models.bill import (Bill, BillInputs, BillingSettings, CheckoutRecord, CheckoutRequest,
                             CheckoutResult, LateCheckoutSettings)
from app.models.booking import STATUS_CHECKED_OUT, Booking
from app.models.user import User
from app.repositories import (booking_repository, discount_repository, guest_repository,
                              room_repository, service_repository)
from app.rules import billing_rules, late_checkout_rules, loyalty_rules, payment_rules, status_rules
from app.services import (audit_service, booking_service, discount_service, housekeeping_service,
                          invoice_service, settings_service)
from app.utils import clock
from app.utils.dates import parse_date, parse_time


@dataclass
class _Prepared:
    """Everything worked out before anything is saved."""
    booking: Booking
    bill: Bill
    code: discount_service.DiscountCode | None
    early_note: str | None


def _billing_settings(conn: sqlite3.Connection) -> BillingSettings:
    """Tax and loyalty numbers from the settings."""
    return BillingSettings(settings_service.get_int(conn, "tax_percent"),
                           settings_service.get_int(conn, "loyalty_point_value_paise"),
                           settings_service.get_int(conn, "loyalty_spend_per_point_paise"))


def _late_settings(conn: sqlite3.Connection) -> LateCheckoutSettings:
    """Late check-out time and percent from the settings."""
    return LateCheckoutSettings(parse_time(settings_service.get_text(conn, "late_checkout_time")),
                                settings_service.get_int(conn, "late_checkout_percent"))


def _check_stay_state(booking: Booking) -> str | None:
    """Only a CHECKED_IN stay can end, and not after its booked check-out date.
    Returns a note for an early check-out, else None."""
    if not status_rules.can_change(booking.status, STATUS_CHECKED_OUT):
        raise BusinessRuleError(messages.STAY_NOT_IN_PROGRESS)
    today, booked_out = clock.today(), parse_date(booking.check_out_date)
    if today > booked_out:
        raise BusinessRuleError(messages.EXTEND_FIRST)
    if today < booked_out:
        return f"Early check-out on {today.isoformat()} (booked until {booking.check_out_date})."
    return None


def _code_of(conn: sqlite3.Connection, user: User, request: CheckoutRequest):
    """The discount code of the request (checked), or None if no code was typed."""
    if request.code_text is None or not str(request.code_text).strip():
        return None
    return discount_service.check_code(conn, user, request.code_text)


def _inputs_without_points(conn: sqlite3.Connection, booking: Booking, request: CheckoutRequest,
                           code) -> BillInputs:
    """The bill amounts before any loyalty points are used."""
    room = room_repository.find_room(conn, booking.room_id)
    checkout_time = request.checkout_time or clock.now().time()
    late = late_checkout_rules.late_charge(room["price_paise"], checkout_time, _late_settings(conn))
    services = service_repository.services_total_paise(conn, booking.id)
    return BillInputs(booking.room_charge_paise, services, late, booking.advance_paise,
                      code.percent if code else 0, 0)


def _max_points(conn: sqlite3.Connection, booking: Booking, inputs: BillInputs) -> int:
    """Most points the guest may use on this bill."""
    gross = billing_rules.gross_amount(inputs)
    after_code = gross - billing_rules.code_discount(gross, inputs.code_percent)
    guest = guest_repository.find_by_id(conn, booking.guest_id)
    return loyalty_rules.max_points_usable(guest["loyalty_points"], after_code,
                                           _billing_settings(conn).point_value_paise)


def _prepare(conn: sqlite3.Connection, user: User | None, request: CheckoutRequest) -> _Prepared:
    """Check everything and calculate the bill. Saves nothing."""
    booking = booking_service.get_booking_as_staff(conn, user, request.booking_id)
    early_note = _check_stay_state(booking)
    code = _code_of(conn, user, request)
    inputs = _inputs_without_points(conn, booking, request, code)
    loyalty_rules.check_points(request.points_used, _max_points(conn, booking, inputs))
    bill = billing_rules.calculate_bill(replace(inputs, points_used=request.points_used),
                                        _billing_settings(conn))
    return _Prepared(booking, bill, code, early_note)


def _balance_method(user: User, bill: Bill, method: str | None) -> str | None:
    """A method is needed when money changes hands (guest pays the balance, or gets money back)."""
    if bill.balance_paise == 0:
        return None
    payment_rules.check_method(user.role, method)
    return method


def preview_bill(conn: sqlite3.Connection, user: User | None, request: CheckoutRequest) -> Bill:
    """The bill as it would be now. Nothing is saved."""
    return _prepare(conn, user, request).bill


def max_points_usable(conn: sqlite3.Connection, user: User | None, request: CheckoutRequest) -> int:
    """How many loyalty points may be used on this bill (for the screen)."""
    booking = booking_service.get_booking_as_staff(conn, user, request.booking_id)
    _check_stay_state(booking)
    inputs = _inputs_without_points(conn, booking, request, _code_of(conn, user, request))
    return _max_points(conn, booking, inputs)


def _save_points(conn: sqlite3.Connection, guest_id: int, bill: Bill) -> None:
    """New balance = old balance - points used + points earned."""
    guest = guest_repository.find_by_id(conn, guest_id)
    new_balance = guest["loyalty_points"] - bill.points_used + bill.points_earned
    guest_repository.set_loyalty_points(conn, guest_id, max(new_balance, 0))


def _try_save_invoice(conn: sqlite3.Connection, booking_id: int,
                      folder: Path | None) -> Path | None:
    """Save the invoice file. A file problem must not undo a finished check-out."""
    try:
        return invoice_service.save_invoice(conn, booking_id, folder)
    except OSError:
        return None


def check_out(conn: sqlite3.Connection, user: User | None, request: CheckoutRequest,
              invoice_folder: Path | None = None) -> CheckoutResult:
    """Finish the stay. All table changes happen together or not at all (AC-10)."""
    prepared = _prepare(conn, user, request)
    booking, bill, code = prepared.booking, prepared.bill, prepared.code
    method = _balance_method(user, bill, request.balance_method)
    record = CheckoutRecord(bill, clock.now_text(), code.id if code else None,
                            prepared.early_note, method)
    with transaction(conn):
        booking_repository.save_checkout(conn, booking.id, record)
        room_repository.set_status(conn, booking.room_id,
                                   housekeeping_service.STATUS_NEEDS_CLEANING)
        if code:
            discount_repository.increment_used(conn, code.id)
        _save_points(conn, booking.guest_id, bill)
        audit_service.log_action(conn, user.id, user.username, "CHECKED_OUT",
                                 f"booking id {booking.id}")
    saved_path = _try_save_invoice(conn, booking.id, invoice_folder)
    finished = Booking.from_row(booking_repository.find_by_id(conn, booking.id))
    return CheckoutResult(finished, bill, saved_path)
