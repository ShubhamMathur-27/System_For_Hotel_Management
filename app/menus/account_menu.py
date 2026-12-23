"""Screens shared by every role: profile, change password, log out."""
from app import messages
from app.services import account_service, auth_service
from app.utils import console
from app.utils.validators import validate_email, validate_name, validate_phone


def _show_profile(profile) -> None:
    """Print the guest's details."""
    console.print_message(f"Name:   {profile.name}")
    console.print_message(f"Phone:  {profile.phone}")
    console.print_message(f"Email:  {profile.email}")
    console.print_message(f"Loyalty points: {profile.loyalty_points}")


def profile_action(conn, session) -> bool:
    """Show the guest's profile and let them update it."""
    profile = account_service.get_my_profile(conn, session.user)
    console.print_heading("My profile")
    _show_profile(profile)
    if not console.ask_yes_no("Update your details? (y/n): "):
        return False
    name = console.ask_or_keep("Name", profile.name, validate_name)
    phone = console.ask_or_keep("Phone", profile.phone, validate_phone)
    email = console.ask_or_keep("Email", profile.email or "", validate_email)
    account_service.update_my_profile(conn, session.user, name, phone, email)
    console.print_message(messages.PROFILE_UPDATED)
    return False


def change_password_action(conn, session) -> bool:
    """Ask for the old and new password and change it."""
    console.print_heading("Change password")
    old_password = console.ask_password("Old password: ")
    new_password = console.ask_new_password("New password (8-64 characters, a letter and a digit): ")
    account_service.change_password(conn, session.user, old_password, new_password)
    console.print_message(messages.PASSWORD_CHANGED)
    return False


def logout_action(conn, session) -> bool:
    """Log the user out. Returns True so the role menu closes."""
    auth_service.logout(conn, session.user)
    session.log_out()
    console.print_message(messages.LOGOUT_DONE)
    return True
