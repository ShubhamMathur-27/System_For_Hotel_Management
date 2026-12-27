"""The feedback form, offered after check-out and from the guest menu."""
from app import messages
from app.menus.booking_picker import choose_booking
from app.services import feedback_service
from app.services.feedback_service import COMMENT_MAX
from app.utils import console
from app.utils.validators import validate_rating, validate_text


def fill_feedback_form(conn, session, booking_id: int) -> None:
    """Ask for the two ratings and an optional comment, then save them."""
    console.print_heading("Your feedback")
    overall = console.ask_valid("Overall rating (1-5): ", validate_rating)
    cleanliness = console.ask_valid("Cleanliness rating (1-5): ", validate_rating)
    comment = console.ask_valid(
        f"Comment (optional, max {COMMENT_MAX} characters, Enter to skip): ",
        lambda text: validate_text(text, COMMENT_MAX, allow_empty=True))
    feedback_service.leave_feedback(conn, session.user, booking_id, overall, cleanliness, comment)
    console.print_message(messages.FEEDBACK_THANKS)


def offer_feedback(conn, session, booking_id: int) -> None:
    """After an invoice: ask if the guest wants to give feedback now."""
    if feedback_service.has_feedback(conn, booking_id):
        return
    if console.ask_yes_no("Fill feedback now? (y/n): "):
        fill_feedback_form(conn, session, booking_id)


def give_feedback_action(conn, session) -> bool:
    """Guest menu: choose a finished stay that has no feedback yet and rate it."""
    console.print_heading("Give feedback")
    waiting = feedback_service.list_waiting(conn, session.user)
    if not waiting:
        console.print_message(messages.NO_FEEDBACK_WAITING)
        return False
    booking = choose_booking(waiting)
    if booking is not None:
        fill_feedback_form(conn, session, booking.id)
    return False
