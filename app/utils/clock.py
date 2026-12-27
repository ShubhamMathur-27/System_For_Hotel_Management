"""The only place that knows the current date and time, so tests can fake it."""
from datetime import date, datetime

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"

# The one allowed global: a fake "now" that only tests set.
_fake_now: datetime | None = None


def now() -> datetime:
    """Return the current date and time (or the fake one in tests)."""
    return _fake_now if _fake_now is not None else datetime.now()


def today() -> date:
    """Return today's date."""
    return now().date()


def now_text() -> str:
    """Return now as text 'YYYY-MM-DD HH:MM:SS' for saving in the database."""
    return now().strftime(TIMESTAMP_FORMAT)


def set_fake_now(value: datetime) -> None:
    """Tests only: make now() return this value."""
    global _fake_now
    _fake_now = value


def clear_fake_now() -> None:
    """Tests only: go back to the real clock."""
    global _fake_now
    _fake_now = None
