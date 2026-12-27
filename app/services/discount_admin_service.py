"""Admin: create, change and switch off discount codes. Admin only."""
import re
import sqlite3

from app import messages
from app.database.connection import transaction
from app.errors import BusinessRuleError, NotFoundError, ValidationError
from app.models.setting import AdminCode
from app.models.user import User
from app.repositories import discount_repository
from app.rules import setting_rules
from app.rules.permission_rules import AREA_ADMIN_SETUP, require_area
from app.services import audit_service
from app.utils import clock
from app.utils.dates import format_date, parse_date

_CODE_FORMAT = re.compile(r"^[A-Z0-9_-]{3,20}$")


def list_codes(conn: sqlite3.Connection, user: User | None) -> list[AdminCode]:
    """Every code, also the ones that are switched off."""
    require_area(user, AREA_ADMIN_SETUP)
    return [AdminCode.from_row(row) for row in discount_repository.list_codes(conn)]


def check_percent(percent) -> int:
    """A whole number from 1 to 100."""
    valid = isinstance(percent, int) and not isinstance(percent, bool)
    if not valid or not 1 <= percent <= 100:
        raise ValidationError(messages.CODE_PERCENT_INVALID)
    return percent


def check_limit(limit, used: int = 0) -> int:
    """A usage limit from 1 up to the maximum; never below the uses so far."""
    maximum = setting_rules.MAX_USAGE_LIMIT
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= maximum:
        raise ValidationError(messages.CODE_LIMIT_INVALID.format(max=maximum))
    if limit < used:
        raise BusinessRuleError(messages.CODE_LIMIT_BELOW_USED.format(used=used))
    return limit


def check_expiry(expiry) -> str:
    """A real date that is today or later, as YYYY-MM-DD."""
    day = parse_date(expiry if expiry is not None else "")
    if day < clock.today():
        raise ValidationError(messages.CODE_EXPIRY_PAST)
    return format_date(day)


def check_code_text(conn: sqlite3.Connection, user: User | None, code) -> str:
    """The code in capital letters if it has a good format and is not used yet."""
    require_area(user, AREA_ADMIN_SETUP)
    text = str(code if code is not None else "").strip().upper()
    if not _CODE_FORMAT.match(text):
        raise ValidationError(messages.CODE_FORMAT_INVALID)
    if discount_repository.find_by_code(conn, text) is not None:
        raise BusinessRuleError(messages.CODE_NAME_USED)
    return text


def create_code(conn: sqlite3.Connection, user: User | None, code: str, percent: int,
                expiry: str, usage_limit: int) -> int:
    """Create a code (saved in capital letters, unique). Returns its id."""
    require_area(user, AREA_ADMIN_SETUP)
    text = check_code_text(conn, user, code)
    percent, expiry_text = check_percent(percent), check_expiry(expiry)
    limit = check_limit(usage_limit)
    with transaction(conn):
        code_id = discount_repository.add_code(conn, text, percent, expiry_text, limit)
        audit_service.log_action(conn, user.id, user.username, "CODE_CREATED", f"code {text}")
    return code_id


def _get_code(conn: sqlite3.Connection, code_id: int) -> sqlite3.Row:
    """The code or NotFoundError."""
    row = discount_repository.find_by_id(conn, code_id)
    if row is None:
        raise NotFoundError(messages.CODE_NOT_FOUND)
    return row


def change_code(conn: sqlite3.Connection, user: User | None, code_id: int, percent: int,
                expiry: str, usage_limit: int) -> None:
    """Change percent, expiry date and usage limit of a code."""
    require_area(user, AREA_ADMIN_SETUP)
    row = _get_code(conn, code_id)
    percent, expiry_text = check_percent(percent), check_expiry(expiry)
    limit = check_limit(usage_limit, row["used_count"])
    with transaction(conn):
        discount_repository.update_code(conn, code_id, percent, expiry_text, limit)
        audit_service.log_action(conn, user.id, user.username, "CODE_CHANGED",
                                 f"code {row['code']}")


def set_code_active(conn: sqlite3.Connection, user: User | None, code_id: int,
                    active: bool) -> None:
    """Switch a code on or off."""
    require_area(user, AREA_ADMIN_SETUP)
    row = _get_code(conn, code_id)
    with transaction(conn):
        discount_repository.set_code_active(conn, code_id, active)
        action = "CODE_SWITCHED_ON" if active else "CODE_SWITCHED_OFF"
        audit_service.log_action(conn, user.id, user.username, action, f"code {row['code']}")
