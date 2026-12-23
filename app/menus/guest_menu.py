"""Menu of a logged-in Guest. More options are added by later phases."""
from app.menus import account_menu, history_view, hotel_search_menu
from app.menus.menu_runner import run_menu


def run(conn, session) -> None:
    """Show the guest menu until the guest logs out."""
    options = [
        ("Search hotels and rooms", hotel_search_menu.search_action),
        ("My stays and points", history_view.my_stays_action),
        ("My profile", account_menu.profile_action),
        ("Change password", account_menu.change_password_action),
        ("Log out", account_menu.logout_action),
    ]
    run_menu("Guest menu", options, conn, session)
