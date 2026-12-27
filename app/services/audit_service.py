"""Saves the audit log: who did what and when."""
import re
import sqlite3

from app import messages
from app.errors import ValidationError
from app.models.report import AuditEntry, AuditFilter, AuditPage
from app.models.user import User
from app.repositories import audit_repository
from app.rules.permission_rules import AREA_REPORTS, require_area
from app.utils import clock
from app.utils.dates import format_date

PAGE_SIZE = 20

# Details that look like "password=..." are a programming mistake: never log secrets.
_SECRET_PATTERN = re.compile(r"(password|passwd|api[_-]?key|secret|token)\s*[=:]", re.IGNORECASE)


def log_action(conn: sqlite3.Connection, user_id: int | None, username: str | None,
               action: str, details: str = "") -> None:
    """Save one audit entry. Refuses details that look like they contain a secret."""
    if _SECRET_PATTERN.search(details):
        raise ValueError("Audit details must never contain passwords or keys.")
    audit_repository.add_entry(conn, user_id, username, action, details, clock.now_text())


def list_page(conn: sqlite3.Connection, user: User | None, filters: AuditFilter,
              page: int = 1) -> AuditPage:
    """One page (20 entries) of the audit log, newest first. Admin only (FR-41)."""
    require_area(user, AREA_REPORTS)
    if filters.date_from and filters.date_to and filters.date_from > filters.date_to:
        raise ValidationError(messages.AUDIT_DATES_REVERSED)
    name = filters.username.strip()
    date_from = format_date(filters.date_from) if filters.date_from else ""
    date_to = format_date(filters.date_to) if filters.date_to else ""
    total = audit_repository.count_matching(conn, name, date_from, date_to)
    pages = max(1, -(-total // PAGE_SIZE))
    page = min(max(1, page), pages)
    rows = audit_repository.list_matching(conn, name, date_from, date_to,
                                          PAGE_SIZE, (page - 1) * PAGE_SIZE)
    return AuditPage([AuditEntry.from_row(row) for row in rows], page, pages, total)
