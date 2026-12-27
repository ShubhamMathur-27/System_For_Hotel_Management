"""Checks for typed input. Each function returns the cleaned value or raises ValidationError."""
import re
from datetime import date

from app import messages
from app.errors import ValidationError
from app.utils.dates import parse_date

NAME_MIN, NAME_MAX = 2, 60
USERNAME_MIN, USERNAME_MAX = 4, 20
PASSWORD_MIN, PASSWORD_MAX = 8, 64
EMAIL_MAX = 100
RATING_MIN, RATING_MAX = 1, 5

_PHONE_PATTERN = re.compile(r"^[6-9]\d{9}$")
_EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
_USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]+$")


def _clean(text) -> str:
    """Turn input into text with the ends trimmed (None becomes empty)."""
    return "" if text is None else str(text).strip()


def validate_text(text, max_length: int, allow_empty: bool = False) -> str:
    """Free text: trimmed, printable, not empty (unless allowed) and not too long."""
    cleaned = _clean(text)
    if not cleaned and not allow_empty:
        raise ValidationError(messages.EMPTY_INPUT)
    if len(cleaned) > max_length:
        raise ValidationError(messages.TEXT_TOO_LONG.format(max=max_length))
    if not cleaned.isprintable():
        raise ValidationError(messages.INVALID_TEXT)
    return cleaned


def validate_name(text) -> str:
    """Name: 2-60 chars, starts with a letter, only letters, spaces and . ' -"""
    cleaned = " ".join(_clean(text).split())
    valid_length = NAME_MIN <= len(cleaned) <= NAME_MAX
    if not valid_length or not cleaned[0].isalpha():
        raise ValidationError(messages.INVALID_NAME)
    if not all(c.isalpha() or c in " .'-" for c in cleaned):
        raise ValidationError(messages.INVALID_NAME)
    return cleaned


def validate_phone(text) -> str:
    """Phone: exactly 10 digits, first digit 6-9 (no spaces, no +91)."""
    cleaned = _clean(text)
    if not _PHONE_PATTERN.match(cleaned):
        raise ValidationError(messages.INVALID_PHONE)
    return cleaned


def validate_email(text) -> str:
    """Email: simple pattern, max 100 chars. Returned in lower case."""
    cleaned = _clean(text).lower()
    if len(cleaned) > EMAIL_MAX or not _EMAIL_PATTERN.match(cleaned):
        raise ValidationError(messages.INVALID_EMAIL)
    return cleaned


def validate_username(text) -> str:
    """Username: 4-20 chars of letters, digits or _. Returned in lower case."""
    cleaned = _clean(text)
    if not USERNAME_MIN <= len(cleaned) <= USERNAME_MAX or not _USERNAME_PATTERN.match(cleaned):
        raise ValidationError(messages.INVALID_USERNAME)
    return cleaned.lower()


def validate_password(text) -> str:
    """Password: 8-64 chars with a letter and a digit. Not trimmed (spaces count)."""
    password = "" if text is None else str(text)
    if not PASSWORD_MIN <= len(password) <= PASSWORD_MAX:
        raise ValidationError(messages.INVALID_PASSWORD)
    if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        raise ValidationError(messages.INVALID_PASSWORD)
    return password


def validate_rating(value) -> int:
    """Rating: a whole number from 1 to 5 (a number or text like '4')."""
    if isinstance(value, bool):
        raise ValidationError(messages.INVALID_RATING)
    cleaned = _clean(value)
    if not re.match(r"^\d+$", cleaned):
        raise ValidationError(messages.INVALID_RATING)
    number = int(cleaned)
    if not RATING_MIN <= number <= RATING_MAX:
        raise ValidationError(messages.INVALID_RATING)
    return number


def validate_date(text) -> date:
    """Date: real calendar date as YYYY-MM-DD."""
    return parse_date(_clean(text))


_TITLE_EXTRA = " .-'&"


def validate_title(text, minimum: int, maximum: int) -> str:
    """A name of a hotel, room type, season or service: letters, digits, spaces and . - ' &
    (it must start with a letter or digit; extra spaces inside are squeezed)."""
    cleaned = " ".join(_clean(text).split())
    valid_length = minimum <= len(cleaned) <= maximum
    if not valid_length or not cleaned[0].isalnum():
        raise ValidationError(messages.NAME_LENGTH.format(min=minimum, max=maximum))
    if not all(c.isalnum() or c in _TITLE_EXTRA for c in cleaned):
        raise ValidationError(messages.NAME_LENGTH.format(min=minimum, max=maximum))
    return cleaned
