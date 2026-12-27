"""Date and time helpers. Dates are text 'YYYY-MM-DD' outside the program."""
import re
from datetime import date, datetime, time, timedelta

from app import messages
from app.errors import ValidationError

DATE_FORMAT = "%Y-%m-%d"
_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TIME_PATTERN = re.compile(r"^\d{1,2}:\d{2}$")
_MONTH_PATTERN = re.compile(r"^\d{4}-\d{2}$")
FRIDAY = 4
SATURDAY = 5


def parse_date(text: str) -> date:
    """Turn 'YYYY-MM-DD' into a date. Raises ValidationError for anything else."""
    cleaned = str(text).strip()
    if not _DATE_PATTERN.match(cleaned):
        raise ValidationError(messages.INVALID_DATE)
    try:
        return datetime.strptime(cleaned, DATE_FORMAT).date()
    except ValueError:  # e.g. 2026-02-30
        raise ValidationError(messages.INVALID_DATE)


def parse_month(text: str) -> date:
    """Turn 'YYYY-MM' into the first day of that month. Raises ValidationError otherwise."""
    cleaned = str(text).strip()
    if not _MONTH_PATTERN.match(cleaned):
        raise ValidationError(messages.INVALID_MONTH)
    try:
        return datetime.strptime(cleaned + "-01", DATE_FORMAT).date()
    except ValueError:  # e.g. 2026-13
        raise ValidationError(messages.INVALID_MONTH)


def format_date(value: date) -> str:
    """Turn a date into 'YYYY-MM-DD'."""
    return value.strftime(DATE_FORMAT)


def parse_time(text: str) -> time:
    """Turn 'HH:MM' (24-hour) into a time. Raises ValidationError for anything else."""
    cleaned = str(text).strip()
    if not _TIME_PATTERN.match(cleaned):
        raise ValidationError(messages.INVALID_TIME)
    try:
        return datetime.strptime(cleaned, "%H:%M").time()
    except ValueError:  # e.g. 25:00
        raise ValidationError(messages.INVALID_TIME)


def nights_between(check_in: date, check_out: date) -> int:
    """Number of nights from check-in to check-out (0 if same day)."""
    return (check_out - check_in).days


def list_nights(check_in: date, check_out: date) -> list[date]:
    """The date of every night of a stay. The check-out day is not a night."""
    return [check_in + timedelta(days=i) for i in range(nights_between(check_in, check_out))]


def is_weekend_night(night: date) -> bool:
    """True for Friday and Saturday nights."""
    return night.weekday() in (FRIDAY, SATURDAY)
