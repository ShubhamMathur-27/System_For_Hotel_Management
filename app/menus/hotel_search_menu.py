"""Screen: search hotels and their rooms (any logged-in role)."""
from app import messages
from app.errors import AppError, ValidationError
from app.menus.hotel_picker import pick_hotel
from app.services import room_service
from app.utils import console
from app.utils.money import format_rupees, parse_rupees
from app.utils.table_printer import print_table


def _ask_filters(conn, session, hotel) -> dict:
    """Ask for room type, price range, floor and sort. Empty answer = skip."""
    type_names = room_service.room_type_names(conn, session.user, hotel.id)
    console.print_heading(f"Search rooms in {hotel.name}")
    console.print_message("Filters: choose one or press Enter to skip a filter.")
    console.print_message("Filter 1 - Room type")
    index = console.ask_choice("Room type: ", ["Any type"] + type_names)
    console.print_message("Filter 2 - Price per night (in rupees)")
    min_price = console.ask_optional("Lowest price you want (Enter to skip): ", parse_rupees)
    max_price = console.ask_optional("Highest price you want (Enter to skip): ",
                                     lambda text: _parse_max_price(text, min_price))
    console.print_message("Filter 3 - Floor")
    floor = console.ask_optional("Floor 1-20 (Enter to skip): ", _parse_floor)
    console.print_message("Sorting")
    sort_index = console.ask_choice("Sort by price: ", ["Low to high", "High to low"])
    return {"room_type": None if index == 0 else type_names[index - 1],
            "min_price_paise": min_price, "max_price_paise": max_price,
            "floor": floor, "sort": "asc" if sort_index == 0 else "desc"}


def _parse_max_price(text: str, min_price: int | None) -> int:
    """Turn typed text into the highest price. Refused at once if it is below the lowest price."""
    max_price = parse_rupees(text)
    room_service.check_price_range(min_price, max_price)
    return max_price


def _parse_floor(text: str) -> int:
    """Turn typed text into a floor number from the allowed range."""
    try:
        floor = int(text.strip())
    except ValueError:
        raise ValidationError(messages.FLOOR_INVALID)
    if not room_service.MIN_FLOOR <= floor <= room_service.MAX_FLOOR:
        raise ValidationError(messages.FLOOR_INVALID)
    return floor


def _show_rooms(rooms) -> None:
    """Print the room table."""
    rows = [[r.room_number, r.room_type, r.floor, format_rupees(r.price_paise), r.status] for r in rooms]
    print_table(["Room", "Type", "Floor", "Price per night", "Status"], rows)


def _search_rooms_of(conn, session, hotel) -> None:
    """Ask filters and show rooms again and again until the user goes back."""
    while True:
        try:
            filters = _ask_filters(conn, session, hotel)
            rooms = room_service.search_rooms(conn, session.user, hotel.id, **filters)
        except AppError as error:
            console.print_error(error.message)
            continue
        if rooms:
            _show_rooms(rooms)
        else:
            console.print_message(messages.NOTHING_FOUND)
        if console.ask_choice("What next? ", ["Search again", "Back"]) == 1:
            return


def search_action(conn, session) -> bool:
    """Menu action: pick a hotel, then search its rooms. Never closes the parent menu."""
    while True:
        hotel = pick_hotel(conn, session)
        if hotel is None:
            return False
        _search_rooms_of(conn, session, hotel)
