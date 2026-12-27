from datetime import date, datetime

import pytest

from app.errors import PermissionDenied, ValidationError
from app.models.report import AuditFilter
from app.services import audit_service


@pytest.fixture
def log(staff_db, fake_clock, admin_user):
    """30 entries: 25 by admin on 10 March, 5 by reception on 11 March."""
    fake_clock(datetime(2026, 3, 10, 9, 0, 0))
    for number in range(25):
        audit_service.log_action(staff_db, admin_user.id, "admin", "TEST", f"entry {number}")
    fake_clock(datetime(2026, 3, 11, 9, 0, 0))
    for number in range(5):
        audit_service.log_action(staff_db, None, "reception", "TEST", f"desk {number}")
    return staff_db


def page(db, user, page_number=1, **filters):
    return audit_service.list_page(db, user, AuditFilter(**filters), page_number)


def test_newest_first_and_twenty_per_page(log, admin_user):
    first = page(log, admin_user)
    assert (first.total, first.pages, first.page, len(first.entries)) == (30, 2, 1, 20)
    assert first.entries[0].details == "desk 4"
    second = page(log, admin_user, 2)
    assert len(second.entries) == 10 and second.entries[-1].details == "entry 0"


def test_page_number_is_kept_inside_the_range(log, admin_user):
    assert page(log, admin_user, 99).page == 2
    assert page(log, admin_user, 0).page == 1
    assert page(log, admin_user, -5).page == 1


def test_filter_by_user_ignores_case(log, admin_user):
    result = page(log, admin_user, username="RECEPTION")
    assert result.total == 5 and {e.username for e in result.entries} == {"reception"}


def test_filter_by_one_date(log, admin_user):
    result = page(log, admin_user, date_from=date(2026, 3, 11), date_to=date(2026, 3, 11))
    assert result.total == 5


def test_filter_by_date_range_and_open_ends(log, admin_user):
    assert page(log, admin_user, date_from=date(2026, 3, 10)).total == 30
    assert page(log, admin_user, date_to=date(2026, 3, 10)).total == 25
    assert page(log, admin_user, date_from=date(2026, 3, 12)).total == 0


def test_filters_work_together(log, admin_user):
    assert page(log, admin_user, username="admin", date_from=date(2026, 3, 11)).total == 0


def test_nothing_found_gives_one_empty_page(log, admin_user):
    result = page(log, admin_user, username="nobody")
    assert (result.total, result.pages, result.entries) == (0, 1, [])


def test_empty_log(staff_db, admin_user):
    staff_db.execute("DELETE FROM audit_log")
    result = page(staff_db, admin_user)
    assert (result.total, result.pages, result.entries) == (0, 1, [])


def test_reversed_dates_refused(log, admin_user):
    with pytest.raises(ValidationError):
        page(log, admin_user, date_from=date(2026, 3, 12), date_to=date(2026, 3, 1))


def test_a_quote_in_the_name_is_only_text(log, admin_user):
    assert page(log, admin_user, username="' OR 1=1 --").total == 0


def test_only_admin_may_read_the_log(log, receptionist_user, guest_user):
    for user in (receptionist_user, guest_user, None):
        with pytest.raises(PermissionDenied):
            page(log, user)
