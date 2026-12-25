"""Rules about the dates of a stay (BRL-02). Pure functions: no database, no printing."""
from datetime import date

from app import messages
from app.errors import ValidationError
from app.models.pricing import StayLimits
from app.utils.dates import nights_between


def check_check_in_not_past(check_in: date, today: date) -> None:
    """Check-in may be today or later."""
    if check_in < today:
        raise ValidationError(messages.CHECKIN_IN_PAST)


def check_stay(check_in: date, check_out: date, limits: StayLimits) -> None:
    """Check-out must be after check-in and the number of nights must be allowed."""
    nights = nights_between(check_in, check_out)
    if nights < 1:
        raise ValidationError(messages.CHECKOUT_BEFORE_CHECKIN)
    if nights < limits.min_nights:
        raise ValidationError(messages.STAY_TOO_SHORT.format(min=limits.min_nights))
    if nights > limits.max_nights:
        raise ValidationError(messages.STAY_TOO_LONG.format(max=limits.max_nights))


def check_check_in_allowed(check_in: date, check_out: date, today: date) -> None:
    """The guest may be checked in from the check-in date up to the last night (BRL-10)."""
    if today < check_in:
        raise ValidationError(messages.CHECKIN_TOO_EARLY.format(date=check_in.isoformat()))
    if today >= check_out:
        raise ValidationError(messages.CHECKIN_TOO_LATE)
