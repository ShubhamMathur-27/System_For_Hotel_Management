"""Menu of a logged-in Guest. More options are added by later phases."""
from app.menus import (account_menu, booking_menu, feedback_menu, history_view, hotel_search_menu,
                       invoice_view)
from app.menus.menu_runner import run_menu


def run(conn, session) -> None:
    """Show the guest menu until the guest logs out."""
    options = [
        ("Search hotels and rooms", hotel_search_menu.search_action),
        ("Book a room", booking_menu.book_room_action),
        ("My bookings", booking_menu.my_bookings_action),
        ("Cancel a booking", booking_menu.cancel_my_booking_action),
        ("My invoices", invoice_view.my_invoices_action),
        ("My stays and points", history_view.my_stays_action),
        ("Give feedback", feedback_menu.give_feedback_action),
        ("My profile", account_menu.profile_action),
        ("Change password", account_menu.change_password_action),
        ("Log out", account_menu.logout_action),
    ]
    run_menu("Guest menu", options, conn, session)
