"""Admin screens for rooms: list, add, change number and floor, maintenance."""
from app import messages
from app.menus.admin_inputs import choose_one, pick_any_hotel
from app.services import room_admin_service
from app.services.room_admin_service import STATUS_MAINTENANCE
from app.utils import console
from app.utils.table_printer import print_table


def _room_label(room) -> str:
    """One room as a menu line."""
    return f"{room.room_number} ({room.room_type}, floor {room.floor}, {room.status})"


def _pick_room(conn, session):
    """Choose a hotel, then one of its rooms. Returns (hotel, room) or None."""
    hotel = pick_any_hotel(conn, session)
    if hotel is None:
        return None
    rooms = room_admin_service.list_rooms(conn, session.user, hotel.id)
    room = choose_one("Room: ", rooms, _room_label)
    return None if room is None else (hotel, room)


def list_action(conn, session) -> bool:
    """Show all rooms of one hotel."""
    console.print_heading("Rooms")
    hotel = pick_any_hotel(conn, session)
    if hotel is None:
        return False
    rooms = room_admin_service.list_rooms(conn, session.user, hotel.id)
    print_table(["Room", "Type", "Floor", "Status"],
                [[r.room_number, r.room_type, r.floor, r.status] for r in rooms])
    return False


def add_action(conn, session) -> bool:
    """Add a room to a hotel."""
    console.print_heading("Add room")
    hotel = pick_any_hotel(conn, session)
    if hotel is None:
        return False
    types = room_admin_service.list_room_types(conn, session.user, hotel.id)
    room_type = choose_one("Room type: ", types, lambda t: t.name)
    if room_type is None:
        return False
    number = console.ask_valid("Room number: ", lambda text: room_admin_service.check_room_number(
        conn, session.user, hotel.id, text))
    floor = console.ask_int("Floor (1-20): ", 1, 20)
    room_admin_service.add_room(conn, session.user, hotel.id, room_type.id, number, floor)
    console.print_message(messages.ROOM_ADDED)
    return False


def update_action(conn, session) -> bool:
    """Change the number and floor of a room (Enter keeps the old value)."""
    console.print_heading("Change room number or floor")
    picked = _pick_room(conn, session)
    if picked is None:
        return False
    hotel, room = picked
    number = console.ask_or_keep("Room number", room.room_number, lambda text: (
        room_admin_service.check_room_number(conn, session.user, hotel.id, text, room.id)))
    floor = console.ask_or_keep("Floor", str(room.floor), room_admin_service.check_floor_text)
    room_admin_service.update_room(conn, session.user, room.id, number, int(floor))
    console.print_message(messages.ROOM_UPDATED)
    return False


def maintenance_action(conn, session) -> bool:
    """Put a room under maintenance, or make it available again."""
    console.print_heading("Room maintenance")
    picked = _pick_room(conn, session)
    if picked is None:
        return False
    room = picked[1]
    turn_on = room.status != STATUS_MAINTENANCE
    future = room_admin_service.set_maintenance(conn, session.user, room.id, turn_on)
    done = messages.ROOM_MAINTENANCE_ON if turn_on else messages.ROOM_MAINTENANCE_OFF
    console.print_message(done)
    if turn_on and future:
        console.print_message(messages.ROOM_MAINTENANCE_WARNING.format(count=future))
    return False
