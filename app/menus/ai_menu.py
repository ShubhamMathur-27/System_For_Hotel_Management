"""The 'Ask AI for a suggestion' screen for one city."""
from app.ai import ai_service
from app.errors import AppError
from app.models.rating import ALL_OPTIONS, OPTION_TITLES
from app.utils import console

TYPE_QUESTION = "Type a short question"


def _ask_option_or_question(conn, session, city_id: int):
    """Let the user pick an option or type a question. Returns a Suggestion or None for Back."""
    titles = [OPTION_TITLES[option] for option in ALL_OPTIONS]
    index = console.ask_choice("What do you need? ", titles + [TYPE_QUESTION, "Back"])
    if index < len(ALL_OPTIONS):
        return ai_service.suggest(conn, session.user, city_id, ALL_OPTIONS[index])
    if index == len(ALL_OPTIONS):
        question = console.ask_text("Your question (max 200 characters): ", max_length=1000,
                                    allow_empty=True)
        return ai_service.suggest_for_question(conn, session.user, city_id, question)
    return None


def ask_ai_action(conn, session, city_id: int) -> None:
    """Show one suggestion for the city. Problems are shown as messages, never as crashes."""
    console.print_heading("Ask AI for a suggestion")
    console.print_message("Note: this is only a suggestion. Ratings of real guests decide.")
    try:
        suggestion = _ask_option_or_question(conn, session, city_id)
    except AppError as error:
        console.print_error(error.message)
        return
    if suggestion is None:
        return
    console.print_message(f"{suggestion.label}: {suggestion.hotel_name}")
    console.print_message(suggestion.reason)
    if suggestion.note:
        console.print_message(suggestion.note)
