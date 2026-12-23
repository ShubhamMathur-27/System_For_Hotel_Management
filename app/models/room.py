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
