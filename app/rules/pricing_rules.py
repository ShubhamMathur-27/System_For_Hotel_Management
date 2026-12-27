"""Price of a stay (BRL-04, BRL-05). Pure functions; all numbers come in as PricingSettings."""
from datetime import date

from app.models.pricing import NightPrice, PriceBreakdown, PricingSettings, Season
from app.utils.dates import is_weekend_night
from app.utils.money import percent_of


def season_applies(night: date, season: Season) -> bool:
    """True if the night is inside the season. A season may cross new year (12-15 to 01-15)."""
    month_day = night.strftime("%m-%d")
    if season.start_md <= season.end_md:
        return season.start_md <= month_day <= season.end_md
    return month_day >= season.start_md or month_day <= season.end_md


def night_percent(night: date, settings: PricingSettings) -> int:
    """Weekend and season percents of one night, added together."""
    percent = settings.weekend_percent if is_weekend_night(night) else 0
    for season in settings.seasons:
        if season_applies(night, season):
            percent += season.percent_change
    return percent


def night_price(base_price_paise: int, night: date, settings: PricingSettings) -> int:
    """Base price plus the night's percent, applied once."""
    return base_price_paise + percent_of(base_price_paise, night_percent(night, settings))


def calculate_price(base_price_paise: int, nights: list[date],
                    settings: PricingSettings) -> PriceBreakdown:
    """Night-by-night prices, long-stay discount and room charge."""
    night_prices = [NightPrice(night, night_price(base_price_paise, night, settings))
                    for night in nights]
    subtotal = sum(item.price_paise for item in night_prices)
    is_long_stay = len(nights) >= settings.long_stay_nights
    discount = percent_of(subtotal, settings.long_stay_percent) if is_long_stay else 0
    return PriceBreakdown(night_prices, subtotal, discount, subtotal - discount)
