"""Simulated payment. There is no real bank: it only makes a payment reference.
It never asks for or stores a card number, UPI PIN or CVV."""
import secrets
import sqlite3

from app import messages
from app.errors import BusinessRuleError
from app.rules import payment_rules
from app.rules.permission_rules import AREA_OWN_ACCOUNT, require_area
from app.services import settings_service
from app.utils import clock


def charge(method: str, amount_paise: int) -> str:
    """Take the payment (simulated) and return a reference like PAY-20261222-483920."""
    if not isinstance(amount_paise, int) or amount_paise <= 0:
        raise BusinessRuleError(messages.PAYMENT_FAILED)
    return f"PAY-{clock.today():%Y%m%d}-{100000 + secrets.randbelow(900000)}"


def check_advance(conn: sqlite3.Connection, room_charge_paise: int, advance_paise: int) -> None:
    """The booking amount must follow the minimum setting and the room charge."""
    minimum = settings_service.get_int(conn, "min_booking_paise")
    payment_rules.check_advance(advance_paise, room_charge_paise, minimum)


def allowed_methods(user) -> tuple[str, ...]:
    """Payment methods this user may choose (guests: UPI, card; staff: also cash)."""
    require_area(user, AREA_OWN_ACCOUNT)
    return payment_rules.allowed_methods(user.role)
