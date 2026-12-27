"""Checking discount codes (one code per bill). Staff only."""
import re
import sqlite3
from dataclasses import dataclass

from app import messages
from app.errors import BusinessRuleError
from app.models.user import User
from app.repositories import discount_repository
from app.rules.permission_rules import AREA_FRONT_DESK, require_area
from app.utils import clock

_CODE_PATTERN = re.compile(r"^[A-Z0-9_-]{1,20}$")


@dataclass
class DiscountCode:
    """A discount code that may be used right now."""
    id: int
    code: str
    percent: int


def check_code(conn: sqlite3.Connection, user: User | None, code_text: str) -> DiscountCode:
    """Return the code if it is active, not expired (the expiry day is fine) and under its limit."""
    require_area(user, AREA_FRONT_DESK)
    text = str(code_text or "").strip().upper()
    row = discount_repository.find_by_code(conn, text) if _CODE_PATTERN.match(text) else None
    if row is None or not row["is_active"]:
        raise BusinessRuleError(messages.CODE_INVALID)
    if row["expiry_date"] < clock.today().isoformat():
        raise BusinessRuleError(messages.CODE_EXPIRED)
    if row["used_count"] >= row["usage_limit"]:
        raise BusinessRuleError(messages.CODE_LIMIT_REACHED)
    return DiscountCode(row["id"], row["code"], row["percent"])
