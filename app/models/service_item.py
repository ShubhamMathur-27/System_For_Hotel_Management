"""Extra services (breakfast, laundry...) and the lines added to a stay."""
import sqlite3
from dataclasses import dataclass


@dataclass
class ServiceItem:
    """A service the hotel sells."""
    id: int
    name: str
    price_paise: int
    is_active: bool = True

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "ServiceItem":
        """Build a ServiceItem from a database row (is_active is optional in the row)."""
        is_active = bool(row["is_active"]) if "is_active" in row.keys() else True
        return cls(row["id"], row["name"], row["price_paise"], is_active)


@dataclass
class NewServiceLine:
    """A service added to a stay. The price is saved as it is on the day."""
    booking_id: int
    service_id: int
    quantity: int
    unit_price_paise: int
    added_on: str
    added_by: int
