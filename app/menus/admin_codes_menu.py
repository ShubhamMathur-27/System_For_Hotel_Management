"""Admin screens for discount codes."""
from app import messages
from app.menus.admin_inputs import choose_one, status_text
from app.rules import setting_rules
from app.services import discount_admin_service as service
from app.utils import console
from app.utils.dates import parse_date
from app.utils.table_printer import print_table


def _expiry_checker(text: str) -> str:
    """A date that is not in the past."""
    parse_date(text)
    return service.check_expiry(text)


def _ask_percent_expiry() -> tuple[int, str]:
    """Ask the percent and the expiry date (each checked at once)."""
    percent = console.ask_int("Discount percent (1-100): ", 1, 100)
    expiry = console.ask_valid("Expiry date (YYYY-MM-DD): ", _expiry_checker)
    return percent, expiry


def list_action(conn, session) -> bool:
    """Show all codes."""
    console.print_heading("Discount codes")
    codes = service.list_codes(conn, session.user)
    print_table(["No.", "Code", "Percent", "Expires", "Used", "Limit", "Status"],
                [[n, c.code, c.percent, c.expiry_date, c.used_count, c.usage_limit,
                  status_text(c.is_active)] for n, c in enumerate(codes, 1)])
    return False


def create_action(conn, session) -> bool:
    """Create a code."""
    console.print_heading("Create discount code")
    code = console.ask_valid("Code (letters, digits, - or _): ",
                             lambda t: service.check_code_text(conn, session.user, t))
    percent, expiry = _ask_percent_expiry()
    limit = console.ask_int("How many times can it be used: ", 1, setting_rules.MAX_USAGE_LIMIT)
    service.create_code(conn, session.user, code, percent, expiry, limit)
    console.print_message(messages.CODE_CREATED)
    return False


def change_action(conn, session) -> bool:
    """Change percent, expiry date and usage limit of a code."""
    console.print_heading("Change discount code")
    code = choose_one("Code: ", service.list_codes(conn, session.user),
                      lambda c: f"{c.code} ({c.percent}%, expires {c.expiry_date}, "
                                f"used {c.used_count}/{c.usage_limit})")
    if code is None:
        return False
    percent, expiry = _ask_percent_expiry()
    limit = console.ask_valid("New usage limit: ", lambda t: service.check_limit(
        int(t) if t.strip().isdigit() else -1, code.used_count))
    service.change_code(conn, session.user, code.id, percent, expiry, limit)
    console.print_message(messages.CODE_UPDATED)
    return False


def switch_action(conn, session) -> bool:
    """Switch a code on or off."""
    console.print_heading("Switch a discount code on or off")
    code = choose_one("Code: ", service.list_codes(conn, session.user),
                      lambda c: f"{c.code} ({status_text(c.is_active)})")
    if code is None:
        return False
    service.set_code_active(conn, session.user, code.id, not code.is_active)
    done = messages.CODE_SWITCHED_OFF if code.is_active else messages.CODE_SWITCHED_ON
    console.print_message(done)
    return False
