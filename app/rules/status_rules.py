"""Allowed booking status changes (BRL-03). Anything else is refused."""
from app import messages
from app.errors import BusinessRuleError
from app.models.booking import (STATUS_BOOKED, STATUS_CANCELLED, STATUS_CHECKED_IN,
                                STATUS_CHECKED_OUT)

ALLOWED_CHANGES = {
    (STATUS_BOOKED, STATUS_CHECKED_IN),
    (STATUS_BOOKED, STATUS_CANCELLED),
    (STATUS_CHECKED_IN, STATUS_CHECKED_OUT),
}


def can_change(old_status: str, new_status: str) -> bool:
    """True if the booking may move from the old status to the new one."""
    return (old_status, new_status) in ALLOWED_CHANGES


def check_status_change(old_status: str, new_status: str) -> None:
    """Raise BusinessRuleError if the move is not allowed."""
    if not can_change(old_status, new_status):
        raise BusinessRuleError(
            messages.STATUS_CHANGE_NOT_ALLOWED.format(old=old_status, new=new_status))
