"""The Guest record (a person who stays in a hotel)."""
import sqlite3
from dataclasses import dataclass


@dataclass
class Guest:
    """A guest. A guest may or may not have a login."""
    id: int
    name: str
    phone: str
    email: str | None
    loyalty_points: int

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Guest":
        """Build a Guest from a database row."""
        return cls(row["id"], row["name"], row["phone"], row["email"], row["loyalty_points"])


@dataclass
class GuestNote:
    """A note a staff member wrote about a guest."""
    id: int
    note: str
    written_by: str
    created_at: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "GuestNote":
        """Build a GuestNote from a database row."""
        return cls(row["id"], row["note"], row["written_by"], row["created_at"])


@dataclass
class StayLine:
    """One booking in a guest's history."""
    booking_number: str | None
    hotel_name: str
    room_number: str
    check_in_date: str
    check_out_date: str
    status: str
    final_bill_paise: int | None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "StayLine":
        """Build a StayLine from a database row."""
        return cls(row["booking_number"], row["hotel_name"], row["room_number"],
                   row["check_in_date"], row["check_out_date"], row["status"],
                   row["final_bill_paise"])


@dataclass
class GuestHistory:
    """Past stays, total spent and loyalty points of one guest."""
    stays: list[StayLine]
    total_spent_paise: int
    loyalty_points: int
