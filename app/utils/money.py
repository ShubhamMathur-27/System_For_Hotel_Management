"""Money helpers. Money is always whole paise (Rs. 1 = 100 paise) - never float."""
import re
from decimal import Decimal

from app import messages
from app.errors import ValidationError

PAISE_PER_RUPEE = 100
MAX_RUPEES = 10_000_000  # Rs. 1 crore: a safe upper limit for typed amounts
# Digits only, or digits grouped by commas in thousands (1,234 / 12,345.50). Max 2 decimals.
_AMOUNT_PATTERN = re.compile(r"^(\d+|\d{1,3}(,\d{3})+)(\.\d{1,2})?$")


def rupees_to_paise(rupees: int) -> int:
    """Convert whole rupees to paise: 500 -> 50000."""
    return rupees * PAISE_PER_RUPEE


def parse_rupees(text: str) -> int:
    """Turn typed text like '1,500.50' into paise (150050). Rejects bad or negative text."""
    cleaned = str(text).strip()
    if not _AMOUNT_PATTERN.match(cleaned):
        raise ValidationError(messages.INVALID_AMOUNT)
    paise = int(Decimal(cleaned.replace(",", "")) * PAISE_PER_RUPEE)
    if paise > MAX_RUPEES * PAISE_PER_RUPEE:
        raise ValidationError(messages.INVALID_AMOUNT)
    return paise


def format_rupees(paise: int) -> str:
    """Show paise as text: 123450 -> 'Rs. 1,234.50'. Negative: '-Rs. 50.00'."""
    sign = "-" if paise < 0 else ""
    rupees, rest = divmod(abs(paise), PAISE_PER_RUPEE)
    return f"{sign}Rs. {rupees:,}.{rest:02d}"


def percent_of(amount_paise: int, percent: int) -> int:
    """Return percent% of an amount in paise, rounded half up (away from zero)."""
    product = amount_paise * percent
    sign = -1 if product < 0 else 1
    return sign * ((abs(product) + 50) // 100)
