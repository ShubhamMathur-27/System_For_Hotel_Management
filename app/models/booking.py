"""Booking records and the booking status names."""
import sqlite3
from dataclasses import dataclass
from datetime import date

STATUS_BOOKED = "BOOKED"
STATUS_CHECKED_IN = "CHECKED_IN"
STATUS_CHECKED_OUT = "CHECKED_OUT"
STATUS_CANCELLED = "CANCELLED"


@dataclass
class BookingRequest:
    """What a user typed to book a room (before it is checked and saved)."""
    guest_id: int
    room_id: int
    check_in: date
    check_out: date
    advance_paise: int
    payment_method: str


@dataclass
class Booking:
    """A saved booking with the names needed to show it."""
    id: int
    booking_number: str
    guest_id: int
    room_id: int
    hotel_id: int
    guest_name: str
    guest_phone: str
    hotel_name: str
    room_number: str
    room_type: str
    check_in_date: str
    check_out_date: str
    nights: int
    status: str
    room_charge_paise: int
    advance_paise: int
    payment_method: str
    payment_reference: str
    refund_paise: int

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Booking":
        """Build a Booking from a database row (see booking_repository.BOOKING_SELECT)."""
        return cls(**{name: row[name] for name in cls.__dataclass_fields__})


@dataclass
class NewBooking:
    """All the values saved for a new booking (dates already as text)."""
    guest_id: int
    room_id: int
    check_in_date: str
    check_out_date: str
    nights: int
    subtotal_paise: int
    long_stay_discount_paise: int
    room_charge_paise: int
    advance_paise: int
    payment_method: str
    payment_reference: str
    created_by: int
    created_at: str


@dataclass
class DueToday:
    """Guests arriving today and guests who should leave today (or are overdue)."""
    arrivals: list[Booking]
    departures: list[Booking]
