"""Refund when a booking is cancelled (BRL-09). Pure function."""
from app.models.pricing import RefundSettings
from app.utils.money import percent_of


def calculate_refund(advance_paise: int, days_before_check_in: int,
                     settings: RefundSettings) -> int:
    """More than full_days before = all of it; half_days or more = half_percent; less = nothing."""
    if days_before_check_in > settings.full_days:
        return advance_paise
    if days_before_check_in >= settings.half_days:
        return percent_of(advance_paise, settings.half_percent)
    return 0
