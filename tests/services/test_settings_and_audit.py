import pytest

from app.errors import BusinessRuleError, NotFoundError
from app.repositories import audit_repository, settings_repository
from app.rules.default_settings import DEFAULT_SETTINGS
from app.services import audit_service, settings_service


def test_get_int_and_text(db):
    settings_repository.set_setting(db, "tax_percent", "12", "now")
    settings_repository.set_setting(db, "late_checkout_time", "12:00", "now")
    assert settings_service.get_int(db, "tax_percent") == 12
    assert settings_service.get_text(db, "late_checkout_time") == "12:00"


def test_unknown_setting_raises(db):
    with pytest.raises(NotFoundError):
        settings_service.get_int(db, "no_such_key")


def test_text_setting_read_as_int_raises(db):
    settings_repository.set_setting(db, "late_checkout_time", "12:00", "now")
    with pytest.raises(BusinessRuleError):
        settings_service.get_int(db, "late_checkout_time")


def test_set_setting_updates_existing(db):
    settings_repository.set_setting(db, "tax_percent", "12", "t1")
    settings_repository.set_setting(db, "tax_percent", "18", "t2")
    assert settings_service.get_int(db, "tax_percent") == 18
    assert len(settings_service.get_all(db)) == 1


def test_default_values_match_the_brd():
    assert DEFAULT_SETTINGS["min_booking_paise"] == 50000
    assert DEFAULT_SETTINGS["tax_percent"] == 12
    assert DEFAULT_SETTINGS["max_nights"] == 30


def test_log_action_saves_entry(db, fake_clock):
    from datetime import datetime
    fake_clock(datetime(2026, 1, 2, 3, 4, 5))
    audit_service.log_action(db, None, "ravi", "LOGIN_FAILED", "wrong password typed")
    entry = audit_repository.list_entries(db)[0]
    assert entry["action"] == "LOGIN_FAILED"
    assert entry["username"] == "ravi"
    assert entry["created_at"] == "2026-01-02 03:04:05"


@pytest.mark.parametrize("details", ["password=abc123", "api_key: XYZ", "Token = 5", "secret=1"])
def test_log_action_refuses_secrets(db, details):
    with pytest.raises(ValueError):
        audit_service.log_action(db, 1, "x", "TEST", details)
    assert audit_repository.list_entries(db) == []
