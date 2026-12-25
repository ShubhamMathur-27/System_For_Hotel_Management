"""Late check-out charge (BRL-11). Pure function."""
from datetime import time

from app.models.bill import LateCheckoutSettings
from app.utils.money import percent_of


def late_charge(base_price_paise: int, checkout_time: time, settings: LateCheckoutSettings) -> int:
    """After the limit time (exactly 12:00:00 is still fine) the charge is a percent of ONE night's
    base price. Early check-out does not change anything here."""
    if checkout_time <= settings.limit:
        return 0
    return percent_of(base_price_paise, settings.percent)
