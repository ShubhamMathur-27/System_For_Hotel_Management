"""Hotel records used by the search screens."""
import sqlite3
from dataclasses import dataclass


@dataclass
class City:
    """A city that has hotels."""
    id: int
    name: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "City":
        """Build a City from a database row."""
        return cls(row["id"], row["name"])


@dataclass
class HotelSummary:
    """One line of the hotel list: name, average rating, review count, lowest price."""
    id: int
    name: str
    average_rating: float | None   # None means no reviews yet
    review_count: int
    lowest_price_paise: int | None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "HotelSummary":
        """Build a HotelSummary from a database row."""
        return cls(row["id"], row["name"], row["average_rating"],
                   row["review_count"], row["lowest_price_paise"])


@dataclass
class AdminHotel:
    """One line of the Admin's hotel list (also hotels that are switched off)."""
    id: int
    name: str
    city_name: str
    is_active: bool

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "AdminHotel":
        """Build an AdminHotel from a database row."""
        return cls(row["id"], row["name"], row["city_name"], bool(row["is_active"]))
