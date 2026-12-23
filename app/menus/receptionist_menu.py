"""Menu of a logged-in Receptionist. More options are added by later phases."""
from app.menus import account_menu, guest_manage_menu, hotel_search_menu
from app.menus.menu_runner import run_menu


def run(conn, session) -> None:
    """Show the receptionist menu until the user logs out."""
    options = [
        ("Search hotels and rooms", hotel_search_menu.search_action),
        ("Guest management", guest_manage_menu.run),
        ("Change password", account_menu.change_password_action),
        ("Log out", account_menu.logout_action),
    ]
    run_menu("Receptionist menu", options, conn, session)
