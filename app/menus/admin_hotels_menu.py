"""Admin screens for hotels: list, add, rename, switch on or off."""
from app import messages
from app.menus.admin_inputs import choose_one, pick_any_hotel, status_text
from app.services import hotel_admin_service, hotel_service
from app.utils import console
from app.utils.table_printer import print_table


def list_action(conn, session) -> bool:
    """Show every hotel with its city and status."""
    console.print_heading("Hotels")
    hotels = hotel_admin_service.list_hotels(conn, session.user)
    rows = [[n, h.name, h.city_name, status_text(h.is_active)] for n, h in enumerate(hotels, 1)]
    print_table(["No.", "Hotel", "City", "Status"], rows)
    return False


def add_action(conn, session) -> bool:
    """Add a hotel to a city from the list."""
    console.print_heading("Add hotel")
    city = choose_one("City: ", hotel_service.list_cities(conn, session.user), lambda c: c.name)
    if city is None:
        return False
    name = console.ask_valid(
        "Hotel name: ", lambda text: hotel_admin_service.check_name(conn, session.user, text))
    hotel_admin_service.add_hotel(conn, session.user, city.id, name)
    console.print_message(messages.HOTEL_ADDED)
    return False


def rename_action(conn, session) -> bool:
    """Give a hotel a new name."""
    console.print_heading("Rename hotel")
    hotel = pick_any_hotel(conn, session)
    if hotel is None:
        return False
    name = console.ask_valid("New name: ", lambda text: (
        hotel_admin_service.check_name(conn, session.user, text, hotel.id)))
    hotel_admin_service.rename_hotel(conn, session.user, hotel.id, name)
    console.print_message(messages.HOTEL_RENAMED)
    return False


def switch_action(conn, session) -> bool:
    """Switch a hotel off (guests cannot see or book it) or on again."""
    console.print_heading("Switch a hotel on or off")
    hotel = pick_any_hotel(conn, session)
    if hotel is None:
        return False
    turn_on = not hotel.is_active
    if turn_on or console.ask_yes_no(f"Switch off {hotel.name}? (y/n): "):
        hotel_admin_service.set_hotel_active(conn, session.user, hotel.id, turn_on)
        done = messages.HOTEL_SWITCHED_ON if turn_on else messages.HOTEL_SWITCHED_OFF
        console.print_message(done)
    return False
