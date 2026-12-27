"""Report maths (BRL for FR-39). Pure functions: no database, no printing."""
import calendar
from datetime import date

TENTHS_OF_PERCENT = 1000     # 100.0 % = 1000 tenths


def month_limits(first_day: date) -> tuple[date, date]:
    """(first day of the month, first day of the next month)."""
    if first_day.month == 12:
        return first_day, date(first_day.year + 1, 1, 1)
    return first_day, date(first_day.year, first_day.month + 1, 1)


def days_in_month(first_day: date) -> int:
    """How many days the month has (February and leap years included)."""
    return calendar.monthrange(first_day.year, first_day.month)[1]


def nights_inside(check_in: date, check_out: date, month_start: date, next_month: date) -> int:
    """How many nights of a stay fall inside the month. The check-out day is not a night."""
    first = max(check_in, month_start)
    last = min(check_out, next_month)
    return max(0, (last - first).days)


def occupancy_tenths(room_nights: int, rooms: int, days: int) -> int:
    """Booked room-nights / (rooms x days), in tenths of a percent, rounded half up."""
    available = rooms * days
    if available <= 0:
        return 0
    return (room_nights * TENTHS_OF_PERCENT + available // 2) // available


def format_percent(tenths: int) -> str:
    """125 -> '12.5%'."""
    return f"{tenths // 10}.{tenths % 10}%"
