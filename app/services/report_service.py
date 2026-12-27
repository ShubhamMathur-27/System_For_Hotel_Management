"""Occupancy and revenue reports. Admin only (FR-39, FR-40)."""
import sqlite3
from datetime import date

from app import messages
from app.errors import NotFoundError
from app.models.report import OccupancyReport, RevenueReport
from app.models.user import User
from app.repositories import hotel_repository, report_repository
from app.rules import report_rules
from app.rules.permission_rules import AREA_REPORTS, require_area
from app.utils.dates import format_date


def occupancy_report(conn: sqlite3.Connection, user: User | None, hotel_id: int,
                     month_start: date) -> OccupancyReport:
    """Booked room-nights / (rooms x days) of one hotel for one month."""
    require_area(user, AREA_REPORTS)
    hotel = hotel_repository.find_hotel(conn, hotel_id)
    if hotel is None:
        raise NotFoundError(messages.HOTEL_NOT_FOUND)
    start, next_month = report_rules.month_limits(month_start)
    stays = report_repository.list_stays_near_month(
        conn, hotel_id, format_date(start), format_date(next_month))
    nights = sum(report_rules.nights_inside(date.fromisoformat(s["check_in_date"]),
                                            date.fromisoformat(s["check_out_date"]),
                                            start, next_month) for s in stays)
    rooms = report_repository.count_rooms(conn, hotel_id)
    days = report_rules.days_in_month(start)
    tenths = report_rules.occupancy_tenths(nights, rooms, days)
    return OccupancyReport(hotel["name"], start, rooms, days, nights, tenths)


def revenue_report(conn: sqlite3.Connection, user: User | None,
                   month_start: date) -> RevenueReport:
    """The money of one month: stays checked out in it, plus cancellation income."""
    require_area(user, AREA_REPORTS)
    month_text = format_date(month_start)[:7]
    sums = report_repository.sum_checkouts_of_month(conn, month_text)
    cancelled = report_repository.sum_cancellation_income(conn, month_text)
    return RevenueReport(month_start, sums["room"], sums["services"], sums["late"],
                         sums["discounts"], sums["tax"], cancelled, sums["checkouts"])
