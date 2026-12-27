"""Checks a typed question (AC-13). A good question is turned into one of the 3 fixed options.
The typed text itself is never sent to the AI (so nobody can slip instructions into it)."""
import re

from app import messages
from app.errors import ValidationError
from app.models.rating import OPTION_BUDGET, OPTION_CLEANLINESS, OPTION_OVERALL

QUESTION_MAX = 200
MIN_LETTER_SHARE = 0.5      # at least half of the characters must be letters

# Word starts that pick an option. Checked in this order (the first match wins).
_KEYWORDS = (
    (OPTION_BUDGET, ("cheap", "budget", "low", "afford", "price", "cost", "economi")),
    (OPTION_CLEANLINESS, ("clean", "hygien", "spotless", "tidy")),
    (OPTION_OVERALL, ("best", "good", "top", "rating", "rated", "recommend", "nice", "great")),
)


def _mostly_letters(text: str) -> bool:
    """True if enough of the characters are ordinary English letters or spaces."""
    letters = sum(1 for c in text if (c.isascii() and c.isalpha()) or c == " ")
    return letters / len(text) >= MIN_LETTER_SHARE


def _find_option(words: list[str]) -> str | None:
    """The option whose keyword starts one of the words, or None."""
    for option, starts in _KEYWORDS:
        if any(word.startswith(start) for word in words for start in starts):
            return option
    return None


def option_from_question(question) -> str:
    """Return the option for a good question, or raise ValidationError for a bad one."""
    text = "" if question is None else str(question).strip()
    if not text or len(text) > QUESTION_MAX or not text.isprintable() or not _mostly_letters(text):
        raise ValidationError(messages.AI_QUESTION_REJECTED)
    option = _find_option(re.findall(r"[a-z]+", text.lower()))
    if option is None:
        raise ValidationError(messages.AI_QUESTION_REJECTED)
    return option
