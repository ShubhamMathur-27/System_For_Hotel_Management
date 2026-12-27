"""Which settings the Admin may change and which values are allowed (docs/01 section 17).
Pure functions: no database, no printing. All allowed ranges live in this one file."""
import re
from dataclasses import dataclass
from datetime import date

from app import messages
from app.errors import ValidationError
from app.utils.dates import parse_time
from app.utils.money import format_rupees

KIND_NUMBER = "number"      # a whole number (days, nights, percent, attempts)
KIND_MONEY = "money"        # stored in paise, typed in rupees
KIND_TIME = "time"          # HH:MM

MAX_PRICE_PAISE = 10_000_000          # Rs. 1,00,000 per night or per service
MAX_USAGE_LIMIT = 100_000
MAX_MONEY_SETTING = 10_000_000        # Rs. 1,00,000
SEASON_PERCENT_MIN, SEASON_PERCENT_MAX = -90, 100
_WHOLE_NUMBER = re.compile(r"^\d{1,12}$")
_MONTH_DAY = re.compile(r"^(\d{1,2})-(\d{1,2})$")
_LEAP_YEAR = 2024                     # lets 02-29 be a valid season day


@dataclass(frozen=True)
class SettingSpec:
    """One changeable setting: how it is shown and which values are allowed."""
    label: str
    kind: str
    minimum: int = 0
    maximum: int = 0


SETTING_SPECS = {
    "weekend_percent": SettingSpec("Weekend extra percent", KIND_NUMBER, 0, 100),
    "tax_percent": SettingSpec("Tax percent", KIND_NUMBER, 0, 100),
    "long_stay_nights": SettingSpec("Long stay from nights", KIND_NUMBER, 1, 365),
    "long_stay_percent": SettingSpec("Long stay discount percent", KIND_NUMBER, 0, 100),
    "min_booking_paise": SettingSpec("Minimum booking amount", KIND_MONEY, 0, MAX_MONEY_SETTING),
    "refund_full_days": SettingSpec("Full refund if more days before than", KIND_NUMBER, 0, 365),
    "refund_half_days": SettingSpec("Part refund from this many days before", KIND_NUMBER, 0, 365),
    "refund_half_percent": SettingSpec("Part refund percent", KIND_NUMBER, 0, 100),
    "late_checkout_time": SettingSpec("Late check-out after (HH:MM)", KIND_TIME),
    "late_checkout_percent": SettingSpec("Late check-out percent", KIND_NUMBER, 0, 100),
    "loyalty_spend_per_point_paise": SettingSpec("Spend for 1 loyalty point", KIND_MONEY, 100, MAX_MONEY_SETTING),
    "loyalty_point_value_paise": SettingSpec("Value of 1 loyalty point", KIND_MONEY, 0, 100_000),
    "min_nights": SettingSpec("Fewest nights per booking", KIND_NUMBER, 1, 365),
    "max_nights": SettingSpec("Most nights per booking", KIND_NUMBER, 1, 365),
    "max_login_attempts": SettingSpec("Wrong logins allowed", KIND_NUMBER, 1, 20),
}


def _out_of_range(spec: SettingSpec) -> ValidationError:
    """The 'must be from X to Y' error (money is shown in rupees)."""
    low, high = spec.minimum, spec.maximum
    if spec.kind == KIND_MONEY:
        low, high = format_rupees(low), format_rupees(high)
    return ValidationError(
        messages.SETTING_OUT_OF_RANGE.format(label=spec.label, min=low, max=high))


def _check_number(spec: SettingSpec, text: str) -> str:
    """A whole number inside the allowed range."""
    if not _WHOLE_NUMBER.match(text) or not spec.minimum <= int(text) <= spec.maximum:
        raise _out_of_range(spec)
    return str(int(text))


def _check_time(text: str) -> str:
    """HH:MM, saved with a leading zero."""
    return parse_time(text).strftime("%H:%M")


def _check_relations(key: str, value: str, current: dict[str, str]) -> None:
    """Rules that compare two settings."""
    merged = {**current, key: value}
    if int(merged["refund_half_days"]) > int(merged["refund_full_days"]):
        raise ValidationError(messages.SETTING_HALF_DAYS_TOO_BIG)
    if int(merged["min_nights"]) > int(merged["max_nights"]):
        raise ValidationError(messages.SETTING_NIGHTS_ORDER)


def check_setting(key: str, text, current: dict[str, str]) -> str:
    """Return the cleaned value to save, or raise ValidationError.
    `text` is the typed value in the saved unit (paise for money).
    `current` = all saved settings."""
    spec = SETTING_SPECS.get(key)
    if spec is None:
        raise ValidationError(messages.SETTING_UNKNOWN.format(name=key))
    cleaned = str(text if text is not None else "").strip()
    value = _check_time(cleaned) if spec.kind == KIND_TIME else _check_number(spec, cleaned)
    _check_relations(key, value, current)
    return value


def check_season_day(text) -> str:
    """A day of the year as MM-DD (a real calendar day), returned with zeros: '01-05'."""
    match = _MONTH_DAY.match(str(text if text is not None else "").strip())
    if match is None:
        raise ValidationError(messages.SEASON_DATE_INVALID)
    month, day = int(match.group(1)), int(match.group(2))
    try:
        date(_LEAP_YEAR, month, day)
    except ValueError:
        raise ValidationError(messages.SEASON_DATE_INVALID)
    return f"{month:02d}-{day:02d}"


def check_season_percent(value) -> int:
    """A whole number from -90 to 100."""
    valid = isinstance(value, int) and not isinstance(value, bool)
    if not valid or not SEASON_PERCENT_MIN <= value <= SEASON_PERCENT_MAX:
        raise ValidationError(messages.SEASON_PERCENT_INVALID.format(
            min=SEASON_PERCENT_MIN, max=SEASON_PERCENT_MAX))
    return value


def _is_inside(day: str, start_md: str, end_md: str) -> bool:
    """True if the 'MM-DD' day is in the range (the range may cross new year)."""
    if start_md <= end_md:
        return start_md <= day <= end_md
    return day >= start_md or day <= end_md


def _days_of_season(start_md: str, end_md: str) -> set[str]:
    """Every 'MM-DD' day a season covers (a season may cross new year)."""
    days, day = set(), date(_LEAP_YEAR, 1, 1)
    for offset in range(366):
        text = date.fromordinal(day.toordinal() + offset).strftime("%m-%d")
        if _is_inside(text, start_md, end_md):
            days.add(text)
    return days


def seasons_overlap(first: tuple[str, str], second: tuple[str, str]) -> bool:
    """True if two (start, end) seasons share at least one day."""
    return bool(_days_of_season(*first) & _days_of_season(*second))


def check_price_paise(price) -> None:
    """A price in paise: a whole number from 1 to the maximum."""
    valid = isinstance(price, int) and not isinstance(price, bool)
    if not valid or not 1 <= price <= MAX_PRICE_PAISE:
        maximum = format_rupees(MAX_PRICE_PAISE)
        raise ValidationError(messages.PRICE_OUT_OF_RANGE.format(max=maximum))
