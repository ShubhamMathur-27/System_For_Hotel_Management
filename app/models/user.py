"""The User record (a login) and the role names."""
import sqlite3
from dataclasses import dataclass

ROLE_GUEST = "GUEST"
ROLE_RECEPTIONIST = "RECEPTIONIST"
ROLE_ADMIN = "ADMIN"
STAFF_ROLES = (ROLE_RECEPTIONIST, ROLE_ADMIN)
ALL_ROLES = (ROLE_GUEST, ROLE_RECEPTIONIST, ROLE_ADMIN)


@dataclass
class User:
    """A person who can log in. Never holds the password or its hash."""
    id: int
    username: str
    role: str
    is_active: bool
    guest_id: int | None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "User":
        """Build a User from a database row."""
        return cls(row["id"], row["username"], row["role"], bool(row["is_active"]), row["guest_id"])
