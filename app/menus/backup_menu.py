"""Admin screens for backups, restore and CSV files."""
from app import messages
from app.menus.admin_inputs import choose_one
from app.services import backup_service, export_service
from app.utils import console
from app.utils.dates import parse_month


def backup_action(conn, session) -> bool:
    """Save a dated copy of the database."""
    console.print_heading("Make a backup")
    path = backup_service.make_backup(conn, session.user)
    console.print_message(messages.BACKUP_DONE.format(name=path.name))
    return False


def restore_action(conn, session) -> bool:
    """Choose a backup and put it in place of the current data."""
    console.print_heading("Restore a backup")
    backups = backup_service.list_backups(session.user)
    chosen = choose_one("Backup: ", backups, lambda b: f"{b.name} ({b.size_bytes // 1024} KB)")
    if chosen is None:
        return False
    if not console.ask_yes_no(f"Replace ALL current data with {chosen.name}? (y/n): "):
        return False
    safety_copy = backup_service.restore_backup(conn, session.user, chosen.name)
    console.print_message(messages.RESTORE_DONE.format(name=safety_copy))
    return False


def export_bookings_action(conn, session) -> bool:
    """Save all bookings as a CSV file."""
    console.print_heading("Export bookings")
    path = export_service.export_bookings(conn, session.user)
    console.print_message(messages.EXPORT_DONE.format(path=path))
    return False


def export_revenue_action(conn, session) -> bool:
    """Save one month of revenue as a CSV file."""
    console.print_heading("Export revenue")
    month = console.ask_valid("Month (YYYY-MM, example 2026-12): ", parse_month)
    path = export_service.export_revenue(conn, session.user, month)
    console.print_message(messages.EXPORT_DONE.format(path=path))
    return False
