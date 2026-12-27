"""Plain data for the Admin's settings and seasons screens."""
import sqlite3
from dataclasses import dataclass


@dataclass
class SettingLine:
    """One setting as shown to the Admin. `value` is the saved text (paise for money)."""
    key: str
    label: str
    kind: str
    value: str


@dataclass
class AdminSeason:
    """A season with its on/off state."""
    id: int
    name: str
    start_md: str
    end_md: str
    percent: int
    is_active: bool

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "AdminSeason":
        """Build an AdminSeason from a database row."""
        return cls(row["id"], row["name"], row["start_md"], row["end_md"],
                   row["percent_change"], bool(row["is_active"]))


@dataclass
class AdminCode:
    """A discount code as shown to the Admin."""
    id: int
    code: str
    percent: int
    expiry_date: str
    usage_limit: int
    used_count: int
    is_active: bool

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "AdminCode":
        """Build an AdminCode from a database row."""
        return cls(row["id"], row["code"], row["percent"], row["expiry_date"],
                   row["usage_limit"], row["used_count"], bool(row["is_active"]))
