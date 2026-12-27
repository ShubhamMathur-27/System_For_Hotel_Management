"""Staff screen: add, search, update guests, notes and history."""
from app import messages
from app.menus.guest_picker import pick_guest, show_guest
from app.menus.history_view import show_history
from app.menus.menu_runner import run_menu
from app.services import guest_service
from app.utils import console
from app.utils.table_printer import print_table
from app.utils.validators import validate_email, validate_name


def add_guest_action(conn, session) -> bool:
    """Add a walk-in guest."""
    console.print_heading("Add guest")
    name = console.ask_valid("Name: ", validate_name)
    phone = console.ask_valid("Phone (10 digits): ",
                              lambda text: guest_service.check_phone_free(conn, session.user, text))
    email = console.ask_valid("Email: ", validate_email)
    guest = guest_service.add_walk_in_guest(conn, session.user, name, phone, email)
    console.print_message(messages.GUEST_ADDED)
    show_guest(guest)
    return False


def search_action(conn, session) -> bool:
    """Search and show guests."""
    console.print_heading("Search guest")
    guest = pick_guest(conn, session)
    if guest is not None:
        show_guest(guest)
    return False


def update_action(conn, session) -> bool:
    """Find a guest and change name, phone or email."""
    console.print_heading("View / update guest")
    guest = pick_guest(conn, session)
    if guest is None:
        return False
    show_guest(guest)
    if not console.ask_yes_no("Update details? (y/n): "):
        return False
    name = console.ask_or_keep("Name", guest.name, validate_name)
    phone = console.ask_or_keep("Phone", guest.phone,
                                lambda t: guest_service.check_phone_free(conn, session.user, t, guest.id))
    email = console.ask_or_keep("Email", guest.email or "", validate_email)
    guest_service.update_guest(conn, session.user, guest.id, name, phone, email)
    console.print_message(messages.GUEST_UPDATED)
    return False


def add_note_action(conn, session) -> bool:
    """Find a guest and add a note."""
    console.print_heading("Add note")
    guest = pick_guest(conn, session)
    if guest is None:
        return False
    note = console.ask_text("Note (1-300 characters): ", max_length=guest_service.NOTE_MAX)
    guest_service.add_note(conn, session.user, guest.id, note)
    console.print_message(messages.NOTE_ADDED)
    return False


def view_notes_action(conn, session) -> bool:
    """Find a guest and show the notes."""
    console.print_heading("View notes")
    guest = pick_guest(conn, session)
    if guest is None:
        return False
    notes = guest_service.list_notes(conn, session.user, guest.id)
    if not notes:
        console.print_message(messages.NO_NOTES)
    else:
        print_table(["When", "By", "Note"], [[n.created_at, n.written_by, n.note] for n in notes])
    return False


def history_action(conn, session) -> bool:
    """Find a guest and show the history."""
    console.print_heading("Guest history")
    guest = pick_guest(conn, session)
    if guest is None:
        return False
    show_history(guest_service.get_history(conn, session.user, guest.id))
    return False


def run(conn, session) -> bool:
    """Guest management menu (action of the receptionist and admin menus)."""
    options = [
        ("Add guest", add_guest_action),
        ("Search guest", search_action),
        ("View / update guest", update_action),
        ("Add note", add_note_action),
        ("View notes", view_notes_action),
        ("Guest history", history_action),
        ("Back", lambda conn, session: True),
    ]
    run_menu("Guest management", options, conn, session)
    return False
