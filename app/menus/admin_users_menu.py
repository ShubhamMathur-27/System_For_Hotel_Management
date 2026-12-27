"""Admin screens for staff logins: list, add, switch on or off."""
from app import messages
from app.menus.admin_inputs import choose_one, status_text
from app.models.user import ROLE_ADMIN, ROLE_RECEPTIONIST
from app.services import user_admin_service
from app.utils import console
from app.utils.table_printer import print_table

ROLES = [("Receptionist", ROLE_RECEPTIONIST), ("Admin", ROLE_ADMIN)]


def list_action(conn, session) -> bool:
    """Show all staff logins."""
    console.print_heading("Staff users")
    staff = user_admin_service.list_staff(conn, session.user)
    rows = [[u.username, u.role, status_text(u.is_active)] for u in staff]
    print_table(["Username", "Role", "Status"], rows)
    return False


def add_action(conn, session) -> bool:
    """Add a Receptionist or Admin."""
    console.print_heading("Add staff user")
    username = console.ask_valid(
        "Username: ", lambda text: user_admin_service.check_new_username(conn, session.user, text))
    password = console.ask_new_password("Password: ")
    role = ROLES[console.ask_choice("Role: ", [label for label, _ in ROLES])][1]
    user_admin_service.add_staff_user(conn, session.user, username, password, role)
    console.print_message(messages.USER_ADDED)
    return False


def switch_action(conn, session) -> bool:
    """Switch a staff login off (or on again)."""
    console.print_heading("Switch a staff user on or off")
    staff = user_admin_service.list_staff(conn, session.user)
    chosen = choose_one("User: ", staff,
                        lambda u: f"{u.username} ({u.role}, {status_text(u.is_active)})")
    if chosen is None:
        return False
    turn_on = not chosen.is_active
    if turn_on or console.ask_yes_no(f"Switch off {chosen.username}? (y/n): "):
        user_admin_service.set_user_active(conn, session.user, chosen.username, turn_on)
        console.print_message(messages.USER_ENABLED if turn_on else messages.USER_DISABLED)
    return False
