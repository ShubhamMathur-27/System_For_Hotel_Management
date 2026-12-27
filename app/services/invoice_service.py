"""Invoices: built from the saved booking, shown on screen and saved as a text file."""
import re
import sqlite3
from pathlib import Path

from app import messages
from app.config import app_config
from app.errors import BusinessRuleError, NotFoundError
from app.models.booking import STATUS_CHECKED_OUT, Booking
from app.models.user import ROLE_GUEST, User
from app.repositories import booking_repository, service_repository
from app.rules.permission_rules import require_role
from app.services import booking_service
from app.utils.money import format_rupees

_NUMBER_PATTERN = re.compile(r"^BK\d+$")
_LABEL_WIDTH = 34


def _line(label: str, paise: int) -> str:
    """One invoice line: a label and an amount."""
    return f"{label.ljust(_LABEL_WIDTH)}{format_rupees(paise).rjust(14)}"


def _header_lines(row: sqlite3.Row) -> list[str]:
    """Who, where and when."""
    return [
        "HOTEL BOOKING SYSTEM - INVOICE", "=" * 48,
        f"Booking: {row['booking_number']}",
        f"Guest:   {row['guest_name']} ({row['guest_phone']})",
        f"Hotel:   {row['hotel_name']}, room {row['room_number']} ({row['room_type']})",
        f"Check-in {row['check_in_date']}   Check-out {row['check_out_date']}   "
        f"Nights {row['nights']}",
        f"Checked in at {row['checked_in_at']}, checked out at {row['checked_out_at']}", "-" * 48]


def _room_lines(row: sqlite3.Row) -> list[str]:
    """Room price and long-stay discount."""
    lines = [_line("Room (all nights)", row["subtotal_paise"])]
    if row["long_stay_discount_paise"]:
        lines.append(_line("Long-stay discount", -row["long_stay_discount_paise"]))
    return lines + [_line("Room charge", row["room_charge_paise"])]


def _extra_lines(row: sqlite3.Row, services: list[sqlite3.Row]) -> list[str]:
    """Services, late charge and the gross amount."""
    lines = [_line(f"  {s['name']} x{s['quantity']} @ {format_rupees(s['unit_price_paise'])}",
                   s["quantity"] * s["unit_price_paise"]) for s in services]
    lines.append(_line("Services total", row["services_total_paise"]))
    if row["late_charge_paise"]:
        lines.append(_line("Late check-out charge", row["late_charge_paise"]))
    gross = row["room_charge_paise"] + row["services_total_paise"] + row["late_charge_paise"]
    return lines + [_line("Gross amount", gross)]


def _discount_lines(row: sqlite3.Row) -> list[str]:
    """Discount code, loyalty points, tax and the final bill."""
    gross = row["room_charge_paise"] + row["services_total_paise"] + row["late_charge_paise"]
    taxable = row["final_bill_paise"] - row["tax_paise"]
    points_discount = gross - row["code_discount_paise"] - taxable
    lines = []
    if row["discount_code"]:
        lines.append(_line(f"Discount code {row['discount_code']}", -row["code_discount_paise"]))
    if row["points_used"]:
        lines.append(_line(f"Loyalty points used ({row['points_used']})", -points_discount))
    return lines + [_line("Tax", row["tax_paise"]), _line("Final bill", row["final_bill_paise"])]


def _closing_lines(row: sqlite3.Row) -> list[str]:
    """Advance, balance, early check-out note and points earned."""
    method = row["balance_payment_method"] or "-"
    balance = row["balance_paise"]
    label = f"Balance to pay ({method})" if balance >= 0 else f"Return to guest ({method})"
    lines = [_line(f"Advance paid ({row['payment_method']})", -row["advance_paise"]),
             _line(label, abs(balance))]
    if row["early_checkout_note"]:
        lines.append(f"Note: {row['early_checkout_note']}")
    return lines + [f"Loyalty points earned: {row['points_earned']}", "=" * 48]


def _render(conn: sqlite3.Connection, booking_id: int) -> str:
    """Build the invoice text from the saved booking."""
    row = booking_repository.find_invoice_row(conn, booking_id)
    services = service_repository.list_booking_services(conn, booking_id)
    lines = (_header_lines(row) + _room_lines(row) + _extra_lines(row, services)
             + _discount_lines(row) + _closing_lines(row))
    return "\n".join(lines)


def get_invoice_text(conn: sqlite3.Connection, user: User | None, booking_id: int) -> str:
    """The invoice of a finished stay. A guest may read only their own."""
    booking = booking_service.get_booking(conn, user, booking_id)
    if booking.status != STATUS_CHECKED_OUT:
        raise BusinessRuleError(messages.INVOICE_NOT_READY)
    return _render(conn, booking.id)


def list_my_invoices(conn: sqlite3.Connection, user: User | None) -> list[Booking]:
    """The logged-in guest's finished stays."""
    require_role(user, (ROLE_GUEST,))
    rows = booking_repository.list_checked_out_by_guest(conn, user.guest_id)
    return [Booking.from_row(row) for row in rows]


def save_invoice(conn: sqlite3.Connection, booking_id: int, folder: Path | None = None) -> Path:
    """Write the invoice to <folder>/<booking number>.txt and return the path."""
    row = booking_repository.find_by_id(conn, booking_id)
    if row is None:
        raise NotFoundError(messages.BOOKING_NOT_FOUND)
    if not _NUMBER_PATTERN.match(row["booking_number"]):
        raise BusinessRuleError(messages.INVOICE_NOT_READY)
    folder = folder or app_config.get_invoice_folder()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{row['booking_number']}.txt"
    path.write_text(_render(conn, booking_id) + "\n", encoding="utf-8")
    return path
