"""Plain records for the reports, the audit viewer and the backup list."""
import sqlite3
from dataclasses import dataclass
from datetime import date


@dataclass
class OccupancyReport:
    """Occupancy of one hotel for one month."""
    hotel_name: str
    month_start: date
    rooms: int
    days: int
    room_nights: int
    percent_tenths: int      # 125 means 12.5 %


@dataclass
class RevenueReport:
    """Money of one month (all hotels). All amounts are paise."""
    month_start: date
    room_paise: int          # room charge after the long-stay discount
    services_paise: int
    late_paise: int
    discounts_paise: int     # discount codes + loyalty points
    tax_paise: int
    cancellation_paise: int  # advance kept on cancelled bookings (advance - refund)
    checkouts: int           # finished stays in the month

    @property
    def total_paise(self) -> int:
        """Bills (room + services + late - discounts + tax) plus cancellation income."""
        bills = (self.room_paise + self.services_paise + self.late_paise
                 - self.discounts_paise + self.tax_paise)
        return bills + self.cancellation_paise


@dataclass
class AuditEntry:
    """One line of the audit log."""
    id: int
    created_at: str
    username: str
    action: str
    details: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "AuditEntry":
        """Build an AuditEntry from a database row."""
        return cls(row["id"], row["created_at"], row["username"] or "-", row["action"],
                   row["details"] or "")


@dataclass
class AuditPage:
    """One page of audit entries (newest first)."""
    entries: list[AuditEntry]
    page: int
    pages: int
    total: int


@dataclass
class AuditFilter:
    """What to look for in the audit log. Empty fields are not used."""
    username: str = ""
    date_from: date | None = None
    date_to: date | None = None


@dataclass
class BackupFile:
    """A backup file on disk."""
    name: str
    size_bytes: int
