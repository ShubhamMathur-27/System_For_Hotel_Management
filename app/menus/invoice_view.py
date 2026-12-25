"""Showing invoices on screen. Guests read their own; check-out shows the new one."""
from app import messages
from app.menus.booking_picker import choose_booking
from app.services import invoice_service
from app.utils import console


def offer_feedback(conn, session, booking_id: int) -> None:
    """Hook for phase 7: the feedback form will be offered here, after the invoice."""
    return None


def show_invoice(conn, session, booking_id: int) -> None:
    """Print the invoice of a finished stay."""
    console.print_message("")
    console.print_message(invoice_service.get_invoice_text(conn, session.user, booking_id))


def my_invoices_action(conn, session) -> bool:
    """Guest menu: list my finished stays and show the invoice of the one I choose."""
    console.print_heading("My invoices")
    stays = invoice_service.list_my_invoices(conn, session.user)
    if not stays:
        console.print_message(messages.NO_INVOICES)
        return False
    booking = choose_booking(stays)
    if booking is not None:
        show_invoice(conn, session, booking.id)
    return False
