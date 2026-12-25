"""Front-desk screens for a stay: check-in, services, extend, due today, cleaning."""
from app import messages
from app.menus.booking_picker import pick_booking
from app.menus.hotel_picker import pick_hotel
from app.models.booking import STATUS_BOOKED, STATUS_CHECKED_IN
from app.services import guest_service, housekeeping_service, stay_service
from app.utils import console
from app.utils.dates import parse_date
from app.utils.money import format_rupees
from app.utils.table_printer import print_table


def check_in_action(conn, session) -> bool:
    """Find a BOOKED booking, show the guest's notes, check the guest in."""
    console.print_heading("Check-in")
    booking = pick_booking(conn, session, (STATUS_BOOKED,))
    if booking is None:
        return False
    for note in guest_service.list_notes(conn, session.user, booking.guest_id):
        console.print_message(f"Note ({note.created_at}, {note.written_by}): {note.note}")
    stay_service.check_in(conn, session.user, booking.id)
    console.print_message(messages.CHECKIN_DONE.format(room=booking.room_number))
    return False


def add_service_action(conn, session) -> bool:
    """Find a checked-in guest and add a service (breakfast, laundry...)."""
    console.print_heading("Add service")
    booking = pick_booking(conn, session, (STATUS_CHECKED_IN,), messages.STAY_NOT_IN_PROGRESS)
    if booking is None:
        return False
    services = stay_service.list_services(conn, session.user)
    print_table(["No.", "Service", "Price"],
                [[n, s.name, format_rupees(s.price_paise)]
                 for n, s in enumerate(services, start=1)])
    index = console.ask_choice("Choose a service: ", [s.name for s in services] + ["Back"])
    if index == len(services):
        return False
    quantity = console.ask_int("Quantity (1-20): ", 1, 20)
    stay_service.add_service(conn, session.user, booking.id, services[index].id, quantity)
    console.print_message(messages.SERVICE_ADDED)
    return False


def extend_stay_action(conn, session) -> bool:
    """Find a booking and move its check-out date later."""
    console.print_heading("Extend stay")
    booking = pick_booking(conn, session, (STATUS_BOOKED, STATUS_CHECKED_IN))
    if booking is None:
        return False
    console.print_message(f"Current check-out: {booking.check_out_date}")

    def valid_date(text: str):
        new_check_out = parse_date(text)
        stay_service.check_extension(conn, booking, new_check_out)
        return new_check_out
    new_check_out = console.ask_valid("New check-out date (YYYY-MM-DD): ", valid_date)
    extended = stay_service.extend_stay(conn, session.user, booking.id, new_check_out)
    console.print_message(messages.EXTEND_DONE.format(date=extended.check_out_date))
    console.print_message(f"New room charge: {format_rupees(extended.room_charge_paise)}")
    return False


def _show_group(title: str, bookings) -> None:
    """Print one list of today's arrivals or departures."""
    console.print_message(title)
    if not bookings:
        console.print_message("  none")
        return
    print_table(["Booking", "Guest", "Room", "Check-in", "Check-out"],
                [[b.booking_number, b.guest_name, b.room_number, b.check_in_date, b.check_out_date]
                 for b in bookings])


def due_today_action(conn, session) -> bool:
    """Pick a hotel and show who arrives and who leaves today."""
    console.print_heading("Due today")
    hotel = pick_hotel(conn, session)
    if hotel is None:
        return False
    due = stay_service.list_due_today(conn, session.user, hotel.id)
    _show_group(f"Arrivals today at {hotel.name}:", due.arrivals)
    _show_group(f"Departures due (today or overdue) at {hotel.name}:", due.departures)
    return False


def housekeeping_action(conn, session) -> bool:
    """Pick a hotel, show the rooms that need cleaning and mark one as cleaned."""
    console.print_heading("Housekeeping")
    hotel = pick_hotel(conn, session)
    if hotel is None:
        return False
    rooms = housekeeping_service.list_rooms_to_clean(conn, session.user, hotel.id)
    if not rooms:
        console.print_message(messages.NOTHING_TO_CLEAN)
        return False
    index = console.ask_choice("Mark as cleaned: ",
                               [f"{r.room_number} ({r.room_type})" for r in rooms] + ["Back"])
    if index < len(rooms):
        housekeeping_service.mark_cleaned(conn, session.user, rooms[index].id)
        console.print_message(messages.ROOM_CLEANED)
    return False
