"""Small input helpers shared by the Admin setup screens. Mistakes are shown at once."""
from app import messages
from app.rules import setting_rules
from app.services import hotel_admin_service
from app.utils import console
from app.utils.money import parse_rupees


def _price_in_paise(text: str) -> int:
    """Typed rupees -> paise, checked against the allowed price range."""
    paise = parse_rupees(text)
    setting_rules.check_price_paise(paise)
    return paise


def ask_price(prompt: str) -> int:
    """Ask for a price in rupees. Returns paise."""
    return console.ask_valid(prompt, _price_in_paise)


def choose_one(prompt: str, items: list, label):
    """Let the user pick one item (label(item) is its text). Returns None for Back or no items."""
    if not items:
        console.print_message(messages.NO_ITEMS)
        return None
    index = console.ask_choice(prompt, [label(item) for item in items] + ["Back"])
    return items[index] if index < len(items) else None


def status_text(is_active: bool) -> str:
    """'On' or 'Off'."""
    return "On" if is_active else "Off"


def pick_any_hotel(conn, session):
    """Let the Admin choose one hotel (also switched off ones). Returns None for Back."""
    hotels = hotel_admin_service.list_hotels(conn, session.user)
    return choose_one("Hotel: ", hotels,
                      lambda h: f"{h.name} ({h.city_name}, {status_text(h.is_active)})")
