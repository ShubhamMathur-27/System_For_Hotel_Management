"""Rules about the booking amount (advance) and payment methods (BRL-06, BRL-08)."""
from app import messages
from app.errors import ValidationError
from app.models.user import ROLE_GUEST
from app.utils.money import format_rupees

METHOD_CASH = "CASH"
METHOD_CARD = "CARD"
METHOD_UPI = "UPI"
GUEST_METHODS = (METHOD_UPI, METHOD_CARD)
STAFF_METHODS = (METHOD_CASH, METHOD_CARD, METHOD_UPI)


def allowed_methods(role: str) -> tuple[str, ...]:
    """Guests pay by UPI or card. Staff may also take cash."""
    return GUEST_METHODS if role == ROLE_GUEST else STAFF_METHODS


def check_method(role: str, method: str) -> None:
    """Refuse a payment method the role may not use."""
    if method not in allowed_methods(role):
        methods = ", ".join(allowed_methods(role))
        raise ValidationError(messages.PAYMENT_METHOD_INVALID.format(methods=methods))


def minimum_advance(room_charge_paise: int, min_booking_paise: int) -> int:
    """A charge below the minimum must be paid in full."""
    return min(room_charge_paise, min_booking_paise)


def check_advance(advance_paise: int, room_charge_paise: int, min_booking_paise: int) -> None:
    """The booking amount must be between the minimum and the room charge."""
    if advance_paise > room_charge_paise:
        charge = format_rupees(room_charge_paise)
        raise ValidationError(messages.ADVANCE_TOO_HIGH.format(charge=charge))
    minimum = minimum_advance(room_charge_paise, min_booking_paise)
    if advance_paise < minimum:
        raise ValidationError(messages.ADVANCE_TOO_LOW.format(min=format_rupees(minimum)))
