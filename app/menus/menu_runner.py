"""Shows a numbered menu again and again. The one place that turns our errors into screen messages."""
from app.errors import AppError
from app.utils import console


def run_menu(title: str, options: list, conn, session) -> None:
    """Show the menu until an action says to leave it.
    options = [(label, action), ...]. An action is a function action(conn, session)
    that returns True when the menu should close (for example Log out or Exit)."""
    labels = [label for label, _ in options]
    while True:
        console.print_heading(title)
        index = console.ask_choice("Choose an option: ", labels)
        try:
            if options[index][1](conn, session):
                return
        except AppError as error:
            console.print_error(error.message)
