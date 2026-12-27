"""Small helpers shared by the stay and billing tests."""
from datetime import date, datetime

from app.models.booking import BookingRequest
from app.services import booking_service


def make_booking(db, staff, guest_id, check_in=date(2026, 3, 5), check_out=date(2026, 3, 8),
                 room=1, advance=50000):
    """Book a room (the clock is 2026-03-01 when the test starts)."""
    request = BookingRequest(guest_id, room, check_in, check_out, advance, "CASH")
    return booking_service.create_booking(db, staff, request)


def go_to(fake_clock, day, hour=10, minute=0, month=3):
    """Move the fake clock."""
    fake_clock(datetime(2026, month, day, hour, minute, 0))


def status_of(db, booking_id):
    return db.execute("SELECT status FROM bookings WHERE id = ?", (booking_id,)).fetchone()[0]


def room_status(db, room_id):
    return db.execute("SELECT status FROM rooms WHERE id = ?", (room_id,)).fetchone()[0]
