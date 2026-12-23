"""Reading input and printing text. Every ask_ function repeats until the input is valid.
Ctrl+C and Ctrl+Z are not caught here: the app runner ends the program politely."""
import getpass
from datetime import date

from app import messages
from app.errors import AppError, ValidationError
from app.utils.dates import parse_date
from app.utils.validators import validate_password, validate_text


def print_heading(text: str) -> None:
    """Print a title with a line under it."""
    print()
    print(text)
    print("-" * len(text))


def print_message(text: str) -> None:
    """Print a normal message."""
    print(text)


def print_error(text: str) -> None:
    """Print an error message for the user."""
    print(f"! {text}")


def ask_valid(prompt: str, validator):
    """Ask until validator(text) stops raising one of our errors. Returns its result."""
    while True:
        answer = input(prompt)
        try:
            return validator(answer)
        except AppError as error:
            print_error(error.message)


def ask_text(prompt: str, max_length: int = 200, allow_empty: bool = False) -> str:
    """Ask for free text."""
    return ask_valid(prompt, lambda text: validate_text(text, max_length, allow_empty))


def _int_validator(minimum: int, maximum: int):
    """Build a checker for whole numbers in a range."""
    def check(text: str) -> int:
        try:
            number = int(text.strip())
        except ValueError:
            raise ValidationError(messages.INVALID_NUMBER_RANGE.format(min=minimum, max=maximum))
        if not minimum <= number <= maximum:
            raise ValidationError(messages.INVALID_NUMBER_RANGE.format(min=minimum, max=maximum))
        return number
    return check


def ask_optional(prompt: str, validator):
    """Like ask_valid, but pressing Enter on an empty line skips the question and returns None."""
    return ask_valid(prompt, lambda text: None if not text.strip() else validator(text))


def ask_or_keep(prompt: str, current: str, validator) -> str:
    """Ask for a new value; pressing Enter keeps the current one."""
    def check(text: str) -> str:
        return current if not text.strip() else validator(text)
    return ask_valid(f"{prompt} [{current}] (Enter = keep): ", check)


def ask_int(prompt: str, minimum: int, maximum: int) -> int:
    """Ask for a whole number between minimum and maximum."""
    return ask_valid(prompt, _int_validator(minimum, maximum))


def ask_date(prompt: str) -> date:
    """Ask for a date as YYYY-MM-DD."""
    return ask_valid(prompt, parse_date)


def ask_choice(prompt: str, options: list[str]) -> int:
    """Show numbered options and return the chosen index (0 is the first option)."""
    for number, option in enumerate(options, start=1):
        print(f"  {number}. {option}")
    check = _int_validator(1, len(options))

    def check_choice(text: str) -> int:
        try:
            return check(text) - 1
        except ValidationError:
            raise ValidationError(messages.INVALID_MENU_CHOICE.format(max=len(options)))

    return ask_valid(prompt, check_choice)


def ask_yes_no(prompt: str) -> bool:
    """Ask a y/n question."""
    def check(text: str) -> bool:
        answer = text.strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        raise ValidationError(messages.INVALID_YES_NO)

    return ask_valid(prompt, check)


def ask_password(prompt: str) -> str:
    """Ask for a password without showing it on screen."""
    return getpass.getpass(prompt)


def ask_new_password(prompt: str) -> str:
    """Ask for a new password twice (hidden) until it is valid and both entries match."""
    while True:
        first = ask_password(prompt)
        try:
            validate_password(first)
        except ValidationError as error:
            print_error(error.message)
            continue
        if ask_password("Repeat password: ") == first:
            return first
        print_error(messages.INVALID_PASSWORD_MISMATCH)
