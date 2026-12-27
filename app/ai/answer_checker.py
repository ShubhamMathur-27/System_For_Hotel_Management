"""Checks the AI's answer (AI-06): it must name exactly one hotel from our list."""
ANSWER_MAX = 2000


def find_hotel(answer, hotel_names: list[str]) -> str | None:
    """The one listed hotel the answer names, or None if the answer is not usable."""
    if answer is None:
        return None
    text = str(answer).strip()
    if not text or len(text) > ANSWER_MAX or not text.isprintable():
        return None
    lowered = text.lower()
    found = []
    for name in sorted(hotel_names, key=len, reverse=True):     # longest name first
        position = lowered.find(name.lower())
        if position >= 0:
            found.append(name)
            lowered = lowered[:position] + " " * len(name) + lowered[position + len(name):]
    return found[0] if len(found) == 1 else None
