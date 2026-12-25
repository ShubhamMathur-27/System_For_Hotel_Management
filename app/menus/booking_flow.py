"""The steps of booking a room. Shared by the guest screen and the staff screen."""
from app import messages
from app.menus.hotel_picker import pick_hotel
from app.models.booking import BookingRequest
from app.services import availability_service, booking_service, payment_service, pricing_service
from app.utils import console
from app.utils.dates import parse_date
from app.utils.money import format_rupees, parse_rupees
from app.utils.table_printer import print_table


def _valid_check_in(text: str):
    """A real date that is not in the past."""
    check_in = parse_date(text)
    availability_service.check_check_in_date(check_in)
    return check_in


def _ask_dates(conn):
    """Ask check-in and check-out; every mistake is reported at once."""
    check_in = console.ask_valid("Check-in date (YYYY-MM-DD): ", _valid_check_in)

    def valid_check_out(text: str):
        check_out = parse_date(text)
        availability_service.check_stay_dates(conn, check_in, check_out)
        return check_out
    return check_in, console.ask_valid("Check-out date (YYYY-MM-DD): ", valid_check_out)


def _choose_room(conn, session, hotel, check_in, check_out):
    """Show the free rooms and let the user pick one. Returns None if none or the user goes back."""
    rooms = availability_service.list_free_rooms(conn, session.user, hotel.id, check_in, check_out)
    if not rooms:
        console.print_message(messages.NO_ROOMS_FREE)
        return None
    console.print_heading(f"Free rooms in {hotel.name}")
    print_table(["No.", "Room", "Type", "Floor", "Price per night"],
                [[n, r.room_number, r.room_type, r.floor, format_rupees(r.price_paise)]
                 for n, r in enumerate(rooms, start=1)])
    labels = [f"{r.room_number} ({r.room_type})" for r in rooms] + ["Back"]
    index = console.ask_choice("Choose a room: ", labels)
    return rooms[index] if index < len(rooms) else None


def _show_quote(quote) -> None:
    """Print the night-by-night price."""
    console.print_heading("Price")
    print_table(["Night", "Price"],
                [[n.night.isoformat(), format_rupees(n.price_paise)] for n in quote.price.nights])
    console.print_message(f"Subtotal:            {format_rupees(quote.price.subtotal_paise)}")
    discount = format_rupees(quote.price.long_stay_discount_paise)
    console.print_message(f"Long-stay discount: -{discount}")
    console.print_message(f"Room charge:         {format_rupees(quote.price.room_charge_paise)}")


def _ask_advance(conn, quote) -> int:
    """Ask the booking amount. If the room charge is very small it must be paid in full."""
    charge = quote.price.room_charge_paise
    if quote.minimum_advance_paise == charge:
        console.print_message(f"This room charge must be paid in full now: {format_rupees(charge)}")
        return charge

    def valid_amount(text: str) -> int:
        paise = parse_rupees(text)
        payment_service.check_advance(conn, charge, paise)
        return paise
    prompt = (f"Booking amount in rupees (from {format_rupees(quote.minimum_advance_paise)} "
              f"to {format_rupees(charge)}): ")
    return console.ask_valid(prompt, valid_amount)


def _ask_method(session) -> str:
    """Ask how the user pays."""
    methods = payment_service.allowed_methods(session.user)
    return methods[console.ask_choice("Payment method: ", list(methods))]


def _confirm_payment(method: str, amount_paise: int) -> bool:
    """Simulated payment screen. Never ask for card numbers, PIN or CVV."""
    console.print_heading("Payment (simulated)")
    console.print_message("This is a practice payment. Never type real card details.")
    if console.ask_yes_no(f"Pay {format_rupees(amount_paise)} by {method}? (y/n): "):
        return True
    console.print_message(messages.PAYMENT_CANCELLED)
    return False


def book_room_for(conn, session, guest_id: int) -> None:
    """Hotel -> dates -> room -> price -> amount -> payment -> saved booking."""
    hotel = pick_hotel(conn, session)
    if hotel is None:
        return
    check_in, check_out = _ask_dates(conn)
    room = _choose_room(conn, session, hotel, check_in, check_out)
    if room is None:
        return
    quote = pricing_service.get_quote(conn, session.user, room.id, check_in, check_out)
    _show_quote(quote)
    advance = _ask_advance(conn, quote)
    method = _ask_method(session)
    if not _confirm_payment(method, advance):
        return
    booking = booking_service.create_booking(
        conn, session.user, BookingRequest(guest_id, room.id, check_in, check_out, advance, method))
    console.print_message(messages.BOOKING_SAVED.format(number=booking.booking_number,
                                                        ref=booking.payment_reference))
