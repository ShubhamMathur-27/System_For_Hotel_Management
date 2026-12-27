"""Front-desk screen: check-out with the final bill."""
from app import messages
from app.menus.booking_picker import pick_booking
from app.menus.feedback_menu import offer_feedback
from app.menus.invoice_view import show_invoice
from app.models.bill import Bill, CheckoutRequest
from app.models.booking import STATUS_CHECKED_IN
from app.services import billing_service, discount_service, payment_service
from app.utils import console
from app.utils.dates import parse_time
from app.utils.money import format_rupees


def _show_bill(bill: Bill) -> None:
    """Print the bill before the user confirms."""
    console.print_heading("Final bill")
    rows = [("Room charge", bill.room_charge_paise), ("Services", bill.services_total_paise),
            ("Late check-out charge", bill.late_charge_paise),
            ("Discount code", -bill.code_discount_paise),
            (f"Loyalty points ({bill.points_used})", -bill.points_discount_paise),
            ("Tax", bill.tax_paise), ("Final bill", bill.final_bill_paise),
            ("Advance paid", -bill.advance_paise)]
    for label, paise in rows:
        console.print_message(f"{label.ljust(24)}{format_rupees(paise).rjust(14)}")
    if bill.balance_paise >= 0:
        balance = format_rupees(bill.balance_paise)
        console.print_message(f"{'Balance to collect'.ljust(24)}{balance.rjust(14)}")
    else:
        amount = format_rupees(-bill.balance_paise)
        console.print_message(messages.REFUND_TO_GUEST.format(amount=amount))


def _ask_code(conn, session) -> str | None:
    """Ask for a discount code (Enter = none). A wrong code is reported at once."""
    code = console.ask_optional("Discount code (Enter to skip): ",
                                lambda text: discount_service.check_code(conn, session.user, text))
    return code.code if code else None


def _ask_points(conn, session, request: CheckoutRequest) -> int:
    """Ask how many loyalty points to use (only if the guest can use some)."""
    maximum = billing_service.max_points_usable(conn, session.user, request)
    if maximum == 0:
        return 0
    return console.ask_int(f"Loyalty points to use (0 to {maximum}, 0 = none): ", 0, maximum)


def _ask_balance_method(session, bill: Bill) -> str | None:
    """Ask how the balance is paid (or returned). No question if the balance is zero."""
    if bill.balance_paise == 0:
        return None
    methods = payment_service.allowed_methods(session.user)
    return methods[console.ask_choice("Payment method for the balance: ", list(methods))]


def checkout_action(conn, session) -> bool:
    """Find a checked-in guest, build the bill, confirm, check out, show the invoice."""
    console.print_heading("Check-out")
    booking = pick_booking(conn, session, (STATUS_CHECKED_IN,), messages.STAY_NOT_IN_PROGRESS)
    if booking is None:
        return False
    when = console.ask_optional("Check-out time HH:MM (Enter = now): ", parse_time)
    code_text = _ask_code(conn, session)
    request = CheckoutRequest(booking.id, code_text, 0, None, when)
    request.points_used = _ask_points(conn, session, request)
    bill = billing_service.preview_bill(conn, session.user, request)
    _show_bill(bill)
    request.balance_method = _ask_balance_method(session, bill)
    if not console.ask_yes_no("Complete the check-out? (y/n): "):
        return False
    result = billing_service.check_out(conn, session.user, request)
    _finish(conn, session, result)
    return False


def _finish(conn, session, result) -> None:
    """Show the result, the invoice, and offer feedback."""
    if result.invoice_path is None:
        console.print_message(messages.CHECKOUT_DONE_NO_FILE)
    else:
        console.print_message(messages.CHECKOUT_DONE.format(path=result.invoice_path))
    show_invoice(conn, session, result.booking.id)
    offer_feedback(conn, session, result.booking.id)
