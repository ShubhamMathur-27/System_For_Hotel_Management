"""Admin screens for reports and the audit log. The backup and CSV screens are in backup_menu."""
from app import messages
from app.menus import backup_menu
from app.menus.admin_inputs import pick_any_hotel
from app.menus.menu_runner import run_menu
from app.models.report import AuditFilter
from app.rules.report_rules import format_percent
from app.services import audit_service, report_service
from app.utils import console
from app.utils.dates import parse_date, parse_month
from app.utils.money import format_rupees
from app.utils.table_printer import print_table

MONTH_PROMPT = "Month (YYYY-MM, example 2026-12): "


def occupancy_action(conn, session) -> bool:
    """Show how full one hotel was in one month."""
    console.print_heading("Occupancy report")
    hotel = pick_any_hotel(conn, session)
    if hotel is None:
        return False
    month = console.ask_valid(MONTH_PROMPT, parse_month)
    report = report_service.occupancy_report(conn, session.user, hotel.id, month)
    print_table(["Item", "Value"], [
        ["Hotel", report.hotel_name], ["Month", f"{report.month_start:%Y-%m}"],
        ["Rooms", report.rooms], ["Days in month", report.days],
        ["Booked room-nights", report.room_nights],
        ["Occupancy", format_percent(report.percent_tenths)]])
    return False


def revenue_action(conn, session) -> bool:
    """Show the money of one month (all hotels)."""
    console.print_heading("Revenue report")
    month = console.ask_valid(MONTH_PROMPT, parse_month)
    report = report_service.revenue_report(conn, session.user, month)
    print_table(["Item", "Amount"], [
        ["Room revenue", format_rupees(report.room_paise)],
        ["Service revenue", format_rupees(report.services_paise)],
        ["Late check-out charges", format_rupees(report.late_paise)],
        ["Discounts (codes and points)", "-" + format_rupees(report.discounts_paise)],
        ["Tax collected", format_rupees(report.tax_paise)],
        ["Cancellation income", format_rupees(report.cancellation_paise)],
        ["Total", format_rupees(report.total_paise)]])
    print(f"Stays checked out in {month:%Y-%m}: {report.checkouts}")
    return False


def _ask_filters() -> AuditFilter:
    """Ask for the three optional filters; Enter skips one."""
    name = console.ask_text("User name (Enter = everyone): ", 50, allow_empty=True)
    date_from = console.ask_optional("From date YYYY-MM-DD (Enter = no limit): ", parse_date)
    date_to = console.ask_optional("To date YYYY-MM-DD (Enter = no limit): ", parse_date)
    return AuditFilter(name, date_from, date_to)


def _show_page(page) -> None:
    """Print one page of the audit log."""
    rows = [[e.created_at, e.username, e.action, e.details] for e in page.entries]
    print_table(["When", "User", "Action", "Details"], rows)
    print(f"Page {page.page} of {page.pages} ({page.total} entries)")


def audit_action(conn, session) -> bool:
    """Show the audit log, newest first, 20 lines per page."""
    console.print_heading("Audit log")
    filters = _ask_filters()
    page_number = 1
    while True:
        page = audit_service.list_page(conn, session.user, filters, page_number)
        if not page.entries:
            console.print_message(messages.AUDIT_NOTHING_FOUND)
            return False
        _show_page(page)
        if page.page >= page.pages or not console.ask_yes_no("Next page? (y/n): "):
            return False
        page_number = page.page + 1


def run(conn, session) -> bool:
    """Reports and data safety menu (an action of the admin menu)."""
    options = [
        ("Occupancy report", occupancy_action), ("Revenue report", revenue_action),
        ("Audit log", audit_action), ("Make a backup", backup_menu.backup_action),
        ("Restore a backup", backup_menu.restore_action),
        ("Export bookings to CSV", backup_menu.export_bookings_action),
        ("Export revenue to CSV", backup_menu.export_revenue_action),
        ("Back", lambda conn, session: True)]
    run_menu("Reports and data safety", options, conn, session)
    return False
