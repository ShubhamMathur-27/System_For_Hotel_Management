"""The first screen: Login, Sign up, Exit."""
from app import messages
from app.errors import AppError
from app.menus import admin_menu, guest_menu, receptionist_menu
from app.menus.menu_runner import run_menu
from app.models.user import ROLE_ADMIN, ROLE_GUEST, ROLE_RECEPTIONIST
from app.services import account_service, auth_service
from app.utils import console
from app.utils.validators import validate_email, validate_name

ROLE_MENUS = {
    ROLE_GUEST: guest_menu.run,
    ROLE_RECEPTIONIST: receptionist_menu.run,
    ROLE_ADMIN: admin_menu.run,
}


def _try_login(conn, session, attempts) -> bool:
    """Ask for the login once. Returns True if the user is now logged in."""
    username = console.ask_text("Username: ", max_length=50)
    password = console.ask_password("Password: ")
    try:
        session.log_in(auth_service.login(conn, username, password, attempts))
    except AppError as error:
        console.print_error(error.message)
        return False
    return True


def login_action(conn, session) -> bool:
    """Login screen: repeat until success or too many wrong attempts, then open the role menu."""
    console.print_heading("Login")
    attempts = auth_service.new_login_attempts(conn)
    while not attempts.is_locked:
        if _try_login(conn, session, attempts):
            user = session.user
            console.print_message(messages.LOGIN_DONE.format(name=user.username, role=user.role))
            ROLE_MENUS[user.role](conn, session)
            return False
    console.print_error(messages.LOGIN_TOO_MANY)
    return False


def sign_up_action(conn, session) -> bool:
    """Sign-up screen for new guests."""
    console.print_heading("Sign up")
    name = console.ask_valid("Full name: ", validate_name)
    phone = console.ask_valid("Phone (10 digits): ",
                              lambda text: account_service.ensure_phone_free_for_signup(conn, text))
    email = console.ask_valid("Email: ", validate_email)
    username = console.ask_valid("Choose a username: ",
                                 lambda text: account_service.ensure_username_free(conn, text))
    password = console.ask_new_password("Choose a password (8-64 characters, a letter and a digit): ")
    account_service.sign_up(conn, name, phone, email, username, password)
    console.print_message(messages.SIGNUP_DONE)
    return False


def exit_action(conn, session) -> bool:
    """Leave the app."""
    console.print_message(messages.GOODBYE)
    return True


def run(conn, session) -> None:
    """Show the first screen until the user chooses Exit."""
    console.print_heading(messages.APP_TITLE)
    options = [("Login", login_action), ("Sign up", sign_up_action), ("Exit", exit_action)]
    run_menu("Main menu", options, conn, session)
