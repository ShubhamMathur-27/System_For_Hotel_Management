"""Lets staff find a booking by typing text, then choose one from the list."""
from app import messages
from app.services import booking_service
from app.utils import console
from app.utils.money import format_rupees
from app.utils.table_printer import print_table


def show_bookings(bookings) -> None:
    """Print bookings as a table."""
    headers = ["No.", "Booking", "Guest", "Hotel", "Room", "Check-in", "Check-out",
               "Status", "Paid", "Refund"]
    print_table(headers,
                [[n, b.booking_number, b.guest_name, b.hotel_name, b.room_number, b.check_in_date,
                  b.check_out_date, b.status, format_rupees(b.advance_paise),
                  format_rupees(b.refund_paise)] for n, b in enumerate(bookings, start=1)])


def choose_booking(bookings):
    """Let the user pick one booking from the table. Returns None for Back."""
    show_bookings(bookings)
    labels = [b.booking_number for b in bookings] + ["Back"]
    index = console.ask_choice("Choose a booking: ", labels)
    return bookings[index] if index < len(bookings) else None


def ask_search_text() -> str:
    """Ask what to search for."""
    return console.ask_text("Booking number, guest name, phone or date YYYY-MM-DD: ",
                            max_length=booking_service.SEARCH_TEXT_MAX)


def pick_booking(conn, session, statuses: tuple, empty_message: str = messages.NOTHING_FOUND):
    """Search, keep only bookings with one of the statuses, and let the user choose.
    Returns None if nothing is found or the user goes back."""
    found = booking_service.find_bookings(conn, session.user, ask_search_text())
    bookings = [b for b in found if b.status in statuses]
    if not bookings:
        console.print_message(empty_message)
        return None
    return choose_booking(bookings)
