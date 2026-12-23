"""Lets staff find one guest: type part of name or phone, then choose from the list."""
from app import messages
from app.models.guest import Guest
from app.services import guest_service
from app.utils import console
from app.utils.table_printer import print_table


def show_guest(guest: Guest) -> None:
    """Print the details of one guest."""
    console.print_message(f"Name:   {guest.name}")
    console.print_message(f"Phone:  {guest.phone}")
    console.print_message(f"Email:  {guest.email}")
    console.print_message(f"Loyalty points: {guest.loyalty_points}")


def pick_guest(conn, session) -> Guest | None:
    """Ask for search text and let the user choose a guest. Returns None if they go back."""
    while True:
        text = console.ask_text("Search guest by name or phone (Enter to go back): ",
                                max_length=guest_service.SEARCH_TEXT_MAX, allow_empty=True)
        if not text:
            return None
        guests = guest_service.search_guests(conn, session.user, text)
        if not guests:
            console.print_message(messages.NOTHING_FOUND)
            continue
        print_table(["No.", "Name", "Phone", "Email"],
                    [[n, g.name, g.phone, g.email] for n, g in enumerate(guests, start=1)])
        index = console.ask_choice("Choose a guest: ", [g.name for g in guests] + ["Search again"])
        if index < len(guests):
            return guests[index]
