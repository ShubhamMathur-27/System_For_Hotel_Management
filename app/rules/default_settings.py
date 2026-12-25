"""First-run default numbers. The ONLY code file that holds default business numbers.
Meaning of each value: docs/01_BUSINESS_RULES.md. The Admin can change them later.
Money is in paise. Percent values are whole numbers."""

DEFAULT_SETTINGS = {
    "weekend_percent": 20,               # Friday and Saturday nights
    "tax_percent": 12,
    "long_stay_nights": 5,               # this many nights or more
    "long_stay_percent": 10,
    "min_booking_paise": 50000,          # Rs. 500
    "refund_full_days": 7,               # MORE than this many days before check-in = full refund
    "refund_half_days": 2,               # this many days or more (up to the line above) = part refund
    "refund_half_percent": 50,
    "late_checkout_time": "12:00",       # after this time a late charge applies
    "late_checkout_percent": 25,         # of one night's base price
    "loyalty_spend_per_point_paise": 10000,  # Rs. 100 of bill = 1 point
    "loyalty_point_value_paise": 100,    # 1 point = Rs. 1
    "min_nights": 1,
    "max_nights": 30,
    "max_login_attempts": 5,
}

# name, start (MM-DD), end (MM-DD), percent change
DEFAULT_SEASONS = [
    ("Peak Season", "12-15", "01-15", 30),
    ("Off Season", "06-01", "08-31", -10),
]

# name, price in rupees
DEFAULT_SERVICES = [
    ("Breakfast", 400),
    ("Dinner", 800),
    ("Laundry", 300),
    ("Spa", 1500),
    ("Airport Pickup", 1000),
    ("Mini Bar", 500),
]
