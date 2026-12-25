"""Plain data for prices, stay limits and refunds. The rules that use them are in app/rules/."""
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Season:
    """A date range every year (month-day to month-day) that changes the price by a percent."""
    name: str
    start_md: str          # 'MM-DD'
    end_md: str            # 'MM-DD' (may be before start_md: the season crosses new year)
    percent_change: int


@dataclass(frozen=True)
class PricingSettings:
    """The numbers needed to price a stay."""
    weekend_percent: int
    seasons: list[Season]
    long_stay_nights: int
    long_stay_percent: int


@dataclass(frozen=True)
class StayLimits:
    """Fewest and most nights one booking may have."""
    min_nights: int
    max_nights: int


@dataclass(frozen=True)
class RefundSettings:
    """Cancel refund: more than full_days before = all back; half_days or more = half_percent."""
    full_days: int
    half_days: int
    half_percent: int


@dataclass
class NightPrice:
    """The price of one night."""
    night: date
    price_paise: int


@dataclass
class PriceBreakdown:
    """Night-by-night prices and the room charge of a stay."""
    nights: list[NightPrice]
    subtotal_paise: int
    long_stay_discount_paise: int
    room_charge_paise: int


@dataclass
class Quote:
    """What the guest sees before paying: the prices and the smallest booking amount allowed."""
    price: PriceBreakdown
    minimum_advance_paise: int
