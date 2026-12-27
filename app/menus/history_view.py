"""Shows a guest's stays, total spent and points. Used by staff and by the guest's own menu."""
from app import messages
from app.services import guest_service
from app.utils import console
from app.utils.money import format_rupees
from app.utils.table_printer import print_table


def show_history(history) -> None:
    """Print the history."""
    if history.stays:
        rows = [[s.booking_number or "-", s.hotel_name, s.room_number, s.check_in_date,
                 s.check_out_date, s.status,
                 "-" if s.final_bill_paise is None else format_rupees(s.final_bill_paise)]
                for s in history.stays]
        print_table(["Booking", "Hotel", "Room", "Check-in", "Check-out", "Status", "Final bill"], rows)
    else:
        console.print_message(messages.NO_STAYS_YET)
    console.print_message(f"Total spent: {format_rupees(history.total_spent_paise)}")
    console.print_message(f"Loyalty points: {history.loyalty_points}")


def my_stays_action(conn, session) -> bool:
    """Guest menu action: the logged-in guest's own stays and points."""
    console.print_heading("My stays and points")
    show_history(guest_service.get_history(conn, session.user, session.user.guest_id))
    return False
