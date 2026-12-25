"""Loads pricing numbers from the settings and prices a stay for the guest to see."""
import sqlite3
from datetime import date

from app.models.pricing import PriceBreakdown, PricingSettings, Quote, Season
from app.models.user import User
from app.repositories import settings_repository
from app.rules import payment_rules, permission_rules, pricing_rules
from app.services import availability_service, settings_service
from app.utils.dates import list_nights


def load_pricing_settings(conn: sqlite3.Connection) -> PricingSettings:
    """Weekend percent, active seasons and long-stay numbers, from the database."""
    seasons = [Season(row["name"], row["start_md"], row["end_md"], row["percent_change"])
               for row in settings_repository.list_seasons(conn)]
    return PricingSettings(settings_service.get_int(conn, "weekend_percent"), seasons,
                           settings_service.get_int(conn, "long_stay_nights"),
                           settings_service.get_int(conn, "long_stay_percent"))


def price_room_stay(conn: sqlite3.Connection, room: sqlite3.Row,
                    check_in: date, check_out: date) -> PriceBreakdown:
    """Price of staying in this room (no permission check: callers check)."""
    return pricing_rules.calculate_price(room["price_paise"], list_nights(check_in, check_out),
                                         load_pricing_settings(conn))


def get_quote(conn: sqlite3.Connection, user: User | None, room_id: int,
              check_in: date, check_out: date) -> Quote:
    """Night-by-night prices and the smallest booking amount (FR-22)."""
    permission_rules.require_area(user, permission_rules.AREA_SEARCH)
    availability_service.check_stay_dates(conn, check_in, check_out)
    room = availability_service.get_bookable_room(conn, room_id)
    price = price_room_stay(conn, room, check_in, check_out)
    min_booking = settings_service.get_int(conn, "min_booking_paise")
    minimum = payment_rules.minimum_advance(price.room_charge_paise, min_booking)
    return Quote(price, minimum)
