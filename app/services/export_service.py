"""Save bookings or a month's revenue as a CSV file. Admin only (FR-43)."""
import csv
import sqlite3
from datetime import date
from pathlib import Path

from app import messages
from app.config import app_config
from app.errors import BusinessRuleError
from app.models.user import User
from app.repositories import report_repository
from app.rules.export_rules import plain_rupees, safe_cell
from app.rules.permission_rules import AREA_REPORTS, require_area
from app.services import audit_service, report_service
from app.utils import clock
from app.utils.dates import format_date

BOOKING_HEADERS = ["Booking number", "Guest", "Hotel", "Room", "Check-in", "Check-out", "Nights",
                   "Status", "Room charge", "Advance", "Refund", "Services", "Late charge",
                   "Tax", "Final bill", "Balance", "Booked at"]


def _booking_line(row: sqlite3.Row) -> list[str]:
    """One CSV line. Text cells are made safe; money cells are plain numbers."""
    words = [row["booking_number"], row["guest"], row["hotel"], row["room_number"],
             row["check_in_date"], row["check_out_date"], row["nights"], row["status"]]
    money = [row["room_charge_paise"], row["advance_paise"], row["refund_paise"],
             row["services_total_paise"], row["late_charge_paise"], row["tax_paise"],
             row["final_bill_paise"], row["balance_paise"]]
    return ([safe_cell(w) for w in words] + [plain_rupees(m) for m in money]
            + [safe_cell(row["created_at"])])


def _write_csv(path: Path, headers: list[str], lines: list[list]) -> Path:
    """Write the file (Excel-friendly UTF-8). A locked or missing folder gives a friendly error."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(headers)
            writer.writerows(lines)
    except OSError:
        raise BusinessRuleError(messages.EXPORT_FAILED)
    return path


def export_bookings(conn: sqlite3.Connection, user: User | None,
                    folder: Path | None = None) -> Path:
    """Every booking to data/exports/bookings_<date>.csv. Returns the path."""
    require_area(user, AREA_REPORTS)
    folder = folder or app_config.get_export_folder()
    lines = [_booking_line(row) for row in report_repository.list_booking_export_rows(conn)]
    path = _write_csv(folder / f"bookings_{format_date(clock.today())}.csv", BOOKING_HEADERS, lines)
    audit_service.log_action(conn, user.id, user.username, "EXPORT_DONE", f"file {path.name}")
    return path


def export_revenue(conn: sqlite3.Connection, user: User | None, month_start: date,
                   folder: Path | None = None) -> Path:
    """One month of revenue to data/exports/revenue_<month>_<date>.csv. Returns the path."""
    require_area(user, AREA_REPORTS)
    folder = folder or app_config.get_export_folder()
    report = report_service.revenue_report(conn, user, month_start)
    lines = [["Room revenue", plain_rupees(report.room_paise)],
             ["Service revenue", plain_rupees(report.services_paise)],
             ["Late check-out charges", plain_rupees(report.late_paise)],
             ["Discounts", plain_rupees(report.discounts_paise)],
             ["Tax collected", plain_rupees(report.tax_paise)],
             ["Cancellation income", plain_rupees(report.cancellation_paise)],
             ["Total", plain_rupees(report.total_paise)]]
    name = f"revenue_{format_date(month_start)[:7]}_{format_date(clock.today())}.csv"
    path = _write_csv(folder / name, ["Item", "Amount (Rs.)"], lines)
    audit_service.log_action(conn, user.id, user.username, "EXPORT_DONE", f"file {path.name}")
    return path
