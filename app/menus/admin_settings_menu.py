"""Admin screens for the business numbers (weekend percent, tax, refund days ...)."""
from app import messages
from app.menus.admin_inputs import choose_one
from app.rules.setting_rules import KIND_MONEY
from app.services import settings_admin_service
from app.utils import console
from app.utils.money import format_rupees, parse_rupees
from app.utils.table_printer import print_table


def show_value(line) -> str:
    """The saved value as the Admin reads it (money in rupees)."""
    return format_rupees(int(line.value)) if line.kind == KIND_MONEY else line.value


def _value_checker(conn, session, line):
    """A checker for typed values: rupees are turned into paise, then the rules run."""
    def check(text: str) -> str:
        typed = str(parse_rupees(text)) if line.kind == KIND_MONEY else text
        return settings_admin_service.check_setting_value(conn, session.user, line.key, typed)
    return check


def list_action(conn, session) -> bool:
    """Show all settings."""
    console.print_heading("Settings")
    lines = settings_admin_service.list_settings(conn, session.user)
    print_table(["No.", "Setting", "Value"], [[n, line.label, show_value(line)]
                                              for n, line in enumerate(lines, 1)])
    return False


def change_action(conn, session) -> bool:
    """Choose a setting and type a new value. A wrong value is refused at once."""
    console.print_heading("Change a setting")
    lines = settings_admin_service.list_settings(conn, session.user)
    line = choose_one("Setting: ", lines, lambda item: f"{item.label} (now {show_value(item)})")
    if line is None:
        return False
    unit = " in rupees" if line.kind == KIND_MONEY else ""
    value = console.ask_valid(f"New value{unit}: ", _value_checker(conn, session, line))
    settings_admin_service.change_setting(conn, session.user, line.key, value)
    console.print_message(messages.SETTING_CHANGED)
    return False
