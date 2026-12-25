"""Plain data for the final bill. The formulas are in app/rules/billing_rules.py."""
from dataclasses import dataclass
from datetime import time


@dataclass(frozen=True)
class LateCheckoutSettings:
    """After this time a late charge of this percent of one night's base price applies."""
    limit: time
    percent: int


@dataclass(frozen=True)
class BillingSettings:
    """Tax and loyalty numbers used in a bill."""
    tax_percent: int
    point_value_paise: int
    spend_per_point_paise: int


@dataclass(frozen=True)
class BillInputs:
    """The amounts a bill is built from."""
    room_charge_paise: int
    services_total_paise: int
    late_charge_paise: int
    advance_paise: int
    code_percent: int          # 0 when no discount code is used
    points_used: int


@dataclass
class Bill:
    """The full bill. A negative balance means money goes back to the guest."""
    room_charge_paise: int
    services_total_paise: int
    late_charge_paise: int
    gross_paise: int
    code_discount_paise: int
    points_used: int
    points_discount_paise: int
    tax_paise: int
    final_bill_paise: int
    advance_paise: int
    balance_paise: int
    points_earned: int


@dataclass
class CheckoutRequest:
    """What the staff member typed at check-out. Empty values mean 'not used'."""
    booking_id: int
    code_text: str | None = None
    points_used: int = 0
    balance_method: str | None = None
    checkout_time: time | None = None      # None = the time now


@dataclass
class CheckoutRecord:
    """Everything saved on the booking at check-out."""
    bill: Bill
    checked_out_at: str
    discount_code_id: int | None
    early_checkout_note: str | None
    balance_payment_method: str | None


@dataclass
class CheckoutResult:
    """The outcome of a check-out. invoice_path is None if the file could not be saved."""
    booking: object            # a Booking (kept simple to avoid a circular import)
    bill: Bill
    invoice_path: object       # a Path or None
