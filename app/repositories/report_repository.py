"""SQL for the reports and the bookings export. Read-only."""
import sqlite3


def count_rooms(conn: sqlite3.Connection, hotel_id: int) -> int:
    """All rooms of a hotel. Rooms under maintenance still count (BRD edge case)."""
    return conn.execute("SELECT COUNT(*) FROM rooms WHERE hotel_id = ?", (hotel_id,)).fetchone()[0]


def list_stays_near_month(conn: sqlite3.Connection, hotel_id: int, month_start: str,
                          next_month: str) -> list[sqlite3.Row]:
    """Dates of every not cancelled booking of the hotel that touches the month."""
    return conn.execute(
        "SELECT b.check_in_date, b.check_out_date FROM bookings b "
        "JOIN rooms r ON r.id = b.room_id "
        "WHERE r.hotel_id = ? AND b.status != 'CANCELLED' "
        "AND b.check_in_date < ? AND b.check_out_date > ?",
        (hotel_id, next_month, month_start),
    ).fetchall()


def sum_checkouts_of_month(conn: sqlite3.Connection, month_text: str) -> sqlite3.Row:
    """Totals of the stays checked out in the month ('YYYY-MM')."""
    return conn.execute(
        "SELECT COUNT(*) AS checkouts, "
        "COALESCE(SUM(room_charge_paise), 0) AS room, "
        "COALESCE(SUM(services_total_paise), 0) AS services, "
        "COALESCE(SUM(late_charge_paise), 0) AS late, "
        "COALESCE(SUM(room_charge_paise + services_total_paise + late_charge_paise "
        "- (final_bill_paise - tax_paise)), 0) AS discounts, "
        "COALESCE(SUM(tax_paise), 0) AS tax "
        "FROM bookings WHERE status = 'CHECKED_OUT' AND substr(checked_out_at, 1, 7) = ?",
        (month_text,),
    ).fetchone()


def sum_cancellation_income(conn: sqlite3.Connection, month_text: str) -> int:
    """Advance kept (advance - refund) on bookings cancelled in the month."""
    return conn.execute(
        "SELECT COALESCE(SUM(advance_paise - refund_paise), 0) FROM bookings "
        "WHERE status = 'CANCELLED' AND substr(cancelled_at, 1, 7) = ?",
        (month_text,),
    ).fetchone()[0]


def list_booking_export_rows(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Every booking with guest, hotel and room names, oldest first."""
    return conn.execute(
        "SELECT b.booking_number, g.name AS guest, h.name AS hotel, r.room_number, "
        "b.check_in_date, b.check_out_date, b.nights, b.status, b.room_charge_paise, "
        "b.advance_paise, b.refund_paise, b.services_total_paise, b.late_charge_paise, "
        "b.tax_paise, b.final_bill_paise, b.balance_paise, b.created_at "
        "FROM bookings b JOIN guests g ON g.id = b.guest_id "
        "JOIN rooms r ON r.id = b.room_id JOIN hotels h ON h.id = r.hotel_id "
        "ORDER BY b.id"
    ).fetchall()
