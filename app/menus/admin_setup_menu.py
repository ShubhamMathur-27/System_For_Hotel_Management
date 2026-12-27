"""Admin setup: users, hotels, rooms, prices, settings, services and discount codes."""
from app.menus import (admin_codes_menu as codes, admin_extras_menu as extras,
                       admin_hotels_menu as hotels, admin_room_types_menu as room_types,
                       admin_rooms_menu as rooms, admin_seasons_menu as seasons,
                       admin_settings_menu as settings, admin_users_menu as users)
from app.menus.menu_runner import run_menu


def _submenu(title: str, options: list):
    """Make an action that opens a small menu with these options and a Back line."""
    def action(conn, session) -> bool:
        run_menu(title, options + [("Back", lambda conn, session: True)], conn, session)
        return False
    return action


def _people_and_places() -> list:
    """Entries for users, hotels, room types and rooms."""
    return [
        ("Users", _submenu("Users", [
            ("Show staff users", users.list_action), ("Add staff user", users.add_action),
            ("Switch a user on or off", users.switch_action)])),
        ("Hotels", _submenu("Hotels", [
            ("Show hotels", hotels.list_action), ("Add hotel", hotels.add_action),
            ("Rename hotel", hotels.rename_action),
            ("Switch a hotel on or off", hotels.switch_action)])),
        ("Room types and prices", _submenu("Room types and prices", [
            ("Show room types and prices", room_types.list_action),
            ("Add room type", room_types.add_action),
            ("Change a price", room_types.change_price_action)])),
        ("Rooms", _submenu("Rooms", [
            ("Show rooms", rooms.list_action), ("Add room", rooms.add_action),
            ("Change room number or floor", rooms.update_action),
            ("Maintenance on or off", rooms.maintenance_action)])),
    ]


def _rules_and_extras() -> list:
    """Entries for settings, seasons, services and discount codes."""
    return [
        ("Settings and seasons", _submenu("Settings and seasons", [
            ("Show settings", settings.list_action), ("Change a setting", settings.change_action),
            ("Show seasons", seasons.list_action), ("Add season", seasons.add_action),
            ("Change season", seasons.change_action),
            ("Switch a season on or off", seasons.switch_action)])),
        ("Services", _submenu("Services", [
            ("Show services", extras.list_action), ("Add service", extras.add_action),
            ("Change a service price", extras.change_price_action),
            ("Switch a service on or off", extras.switch_action)])),
        ("Discount codes", _submenu("Discount codes", [
            ("Show codes", codes.list_action), ("Create code", codes.create_action),
            ("Change code", codes.change_action),
            ("Switch a code on or off", codes.switch_action)])),
    ]


def run(conn, session) -> bool:
    """Admin setup menu (an action of the admin menu)."""
    options = _people_and_places() + _rules_and_extras() + [("Back", lambda conn, session: True)]
    run_menu("Admin setup", options, conn, session)
    return False
