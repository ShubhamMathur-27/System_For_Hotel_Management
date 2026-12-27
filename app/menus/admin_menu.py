"""Menu of a logged-in Admin. More options are added by later phases."""
from app.menus import (account_menu, admin_setup_menu, booking_menu, front_desk_menu,
                       guest_manage_menu, hotel_search_menu, report_menu)
from app.menus.menu_runner import run_menu


def run(conn, session) -> None:
    """Show the admin menu until the user logs out."""
    options = [
        ("Search hotels and rooms", hotel_search_menu.search_action),
        ("Book a room for a guest", booking_menu.staff_book_action),
        ("Find booking", booking_menu.find_booking_action),
        ("Cancel a booking", booking_menu.staff_cancel_action),
        ("Front desk (check-in, check-out)", front_desk_menu.run),
        ("Guest management", guest_manage_menu.run),
        ("Admin setup (users, hotels, prices, settings)", admin_setup_menu.run),
        ("Reports and data safety (reports, audit log, backup, CSV)", report_menu.run),
        ("Change password", account_menu.change_password_action),
        ("Log out", account_menu.logout_action),
    ]
    run_menu("Admin menu", options, conn, session)
