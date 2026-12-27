"""Rules for CSV files. Pure functions."""

_FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value) -> str:
    """Text for a CSV cell. A text that starts like a spreadsheet formula gets a ' in front,
    so Excel shows it as plain text and never runs it."""
    text = "" if value is None else str(value)
    if text.startswith(_FORMULA_STARTS):
        return "'" + text
    return text


def plain_rupees(paise) -> str:
    """Paise as plain rupees for a spreadsheet: 123450 -> '1234.50'. None -> ''."""
    if paise is None:
        return ""
    sign = "-" if paise < 0 else ""
    rupees, rest = divmod(abs(paise), 100)
    return f"{sign}{rupees}.{rest:02d}"
