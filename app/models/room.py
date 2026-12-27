"""Room record used by the search screens."""
import sqlite3
from dataclasses import dataclass


@dataclass
class RoomInfo:
    """One room with its type, floor, price per night and status."""
    id: int
    room_number: str
    room_type: str
    floor: int
    price_paise: int
    status: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "RoomInfo":
        """Build a RoomInfo from a database row."""
        return cls(row["id"], row["room_number"], row["room_type"],
                   row["floor"], row["price_paise"], row["status"])


@dataclass
class RoomTypeInfo:
    """A room type of a hotel with its base price per night."""
    id: int
    hotel_id: int
    name: str
    price_paise: int
    is_active: bool

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "RoomTypeInfo":
        """Build a RoomTypeInfo from a database row."""
        return cls(row["id"], row["hotel_id"], row["name"], row["base_price_paise"],
                   bool(row["is_active"]))


@dataclass
class AdminRoom:
    """One room in the Admin's room list."""
    id: int
    hotel_id: int
    room_number: str
    floor: int
    status: str
    room_type: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "AdminRoom":
        """Build an AdminRoom from a database row."""
        return cls(row["id"], row["hotel_id"], row["room_number"], row["floor"],
                   row["status"], row["room_type"])
