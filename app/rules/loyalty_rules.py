"""Loyalty points (BRL-14). Pure functions."""
from app import messages
from app.errors import ValidationError


def points_earned(final_bill_paise: int, spend_per_point_paise: int) -> int:
    """One point for every full Rs. 100 of the final bill."""
    return max(final_bill_paise, 0) // spend_per_point_paise


def max_points_usable(guest_points: int, amount_paise: int, point_value_paise: int) -> int:
    """At most the points the guest owns, and at most what the amount can take."""
    return min(guest_points, max(amount_paise, 0) // point_value_paise)


def check_points(points, maximum: int) -> None:
    """Points to use must be a whole number from 0 up to the maximum."""
    if isinstance(points, bool) or not isinstance(points, int) or points < 0:
        raise ValidationError(messages.POINTS_INVALID)
    if points > maximum:
        raise ValidationError(messages.POINTS_TOO_MANY.format(max=maximum))
