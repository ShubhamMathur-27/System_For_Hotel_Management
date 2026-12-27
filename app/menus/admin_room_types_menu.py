"""Admin screens for room types and their prices."""
from app import messages
from app.menus.admin_inputs import ask_price, choose_one, pick_any_hotel, status_text
from app.services import room_admin_service
from app.utils import console
from app.utils.money import format_rupees
from app.utils.table_printer import print_table


def _show_types(types) -> None:
    """Print room types as a table."""
    rows = [[n, t.name, format_rupees(t.price_paise), status_text(t.is_active)]
            for n, t in enumerate(types, 1)]
    print_table(["No.", "Room type", "Price per night", "Status"], rows)


def list_action(conn, session) -> bool:
    """Show the room types and prices of one hotel."""
    console.print_heading("Room types and prices")
    hotel = pick_any_hotel(conn, session)
    if hotel is not None:
        _show_types(room_admin_service.list_room_types(conn, session.user, hotel.id))
    return False


def add_action(conn, session) -> bool:
    """Add a room type with its price to a hotel."""
    console.print_heading("Add room type")
    hotel = pick_any_hotel(conn, session)
    if hotel is None:
        return False
    name = console.ask_valid("Room type name: ", lambda text: (
        room_admin_service.check_type_name(conn, session.user, hotel.id, text)))
    price = ask_price("Price per night in rupees: ")
    room_admin_service.add_room_type(conn, session.user, hotel.id, name, price)
    console.print_message(messages.ROOM_TYPE_ADDED)
    return False


def change_price_action(conn, session) -> bool:
    """Change the price of a room type. New bookings use it; old ones keep theirs."""
    console.print_heading("Change a room price")
    hotel = pick_any_hotel(conn, session)
    if hotel is None:
        return False
    types = room_admin_service.list_room_types(conn, session.user, hotel.id)
    chosen = choose_one("Room type: ", types,
                        lambda t: f"{t.name} ({format_rupees(t.price_paise)})")
    if chosen is None:
        return False
    price = ask_price(f"New price per night in rupees (now {format_rupees(chosen.price_paise)}): ")
    room_admin_service.change_room_type_price(conn, session.user, chosen.id, price)
    console.print_message(messages.PRICE_CHANGED)
    return False
