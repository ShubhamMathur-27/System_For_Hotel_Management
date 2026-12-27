"""Screens for booking: book, my bookings, find a booking, cancel."""
from app import messages
from app.menus.booking_flow import book_room_for
from app.menus.booking_picker import ask_search_text, choose_booking, show_bookings
from app.menus.guest_picker import pick_guest, show_guest
from app.models.booking import STATUS_BOOKED
from app.services import booking_service, guest_service
from app.utils import console
from app.utils.money import format_rupees


def _cancel_with_confirmation(conn, session, booking) -> None:
    """Show the refund, ask to confirm, then cancel."""
    refund = booking_service.preview_refund(conn, session.user, booking.id)
    console.print_message(
        f"If you cancel {booking.booking_number} now, the refund is {format_rupees(refund)}.")
    if console.ask_yes_no("Cancel this booking? (y/n): "):
        cancelled = booking_service.cancel_booking(conn, session.user, booking.id)
        refund_text = format_rupees(cancelled.refund_paise)
        console.print_message(messages.CANCEL_DONE.format(refund=refund_text))


def _cancellable(bookings) -> list:
    """Only BOOKED bookings can be cancelled."""
    return [b for b in bookings if b.status == STATUS_BOOKED]


def book_room_action(conn, session) -> bool:
    """Guest: book a room for myself."""
    console.print_heading("Book a room")
    book_room_for(conn, session, session.user.guest_id)
    return False


def staff_book_action(conn, session) -> bool:
    """Staff: pick a guest (notes are shown first), then book a room for them."""
    console.print_heading("Book a room for a guest")
    guest = pick_guest(conn, session)
    if guest is None:
        return False
    show_guest(guest)
    for note in guest_service.list_notes(conn, session.user, guest.id):
        console.print_message(f"Note ({note.created_at}, {note.written_by}): {note.note}")
    book_room_for(conn, session, guest.id)
    return False


def my_bookings_action(conn, session) -> bool:
    """Guest: list my bookings."""
    console.print_heading("My bookings")
    bookings = booking_service.list_my_bookings(conn, session.user)
    if bookings:
        show_bookings(bookings)
    else:
        console.print_message(messages.NO_BOOKINGS)
    return False


def find_booking_action(conn, session) -> bool:
    """Staff: find bookings by number, guest name, phone or date."""
    console.print_heading("Find booking")
    text = ask_search_text()
    bookings = booking_service.find_bookings(conn, session.user, text)
    if bookings:
        show_bookings(bookings)
    else:
        console.print_message(messages.NOTHING_FOUND)
    return False


def cancel_my_booking_action(conn, session) -> bool:
    """Guest: cancel one of my bookings."""
    console.print_heading("Cancel a booking")
    bookings = _cancellable(booking_service.list_my_bookings(conn, session.user))
    if not bookings:
        console.print_message(messages.NO_CANCELLABLE_BOOKINGS)
        return False
    booking = choose_booking(bookings)
    if booking is not None:
        _cancel_with_confirmation(conn, session, booking)
    return False


def staff_cancel_action(conn, session) -> bool:
    """Staff: find a booking, then cancel it."""
    console.print_heading("Cancel a booking")
    text = ask_search_text()
    bookings = _cancellable(booking_service.find_bookings(conn, session.user, text))
    if not bookings:
        console.print_message(messages.NO_CANCELLABLE_BOOKINGS)
        return False
    booking = choose_booking(bookings)
    if booking is not None:
        _cancel_with_confirmation(conn, session, booking)
    return False
