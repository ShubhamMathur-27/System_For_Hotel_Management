"""Lets the user pick a city and then a hotel. Used by every task that needs one hotel."""
from app import messages
from app.menus.ai_menu import ask_ai_action
from app.models.hotel import HotelSummary
from app.services import hotel_service
from app.utils import console
from app.utils.money import format_rupees
from app.utils.table_printer import print_table

ASK_AI = "Ask AI for a suggestion"


def rating_text(hotel: HotelSummary) -> str:
    """'4.5 / 5' or 'No reviews yet'."""
    if hotel.average_rating is None:
        return messages.NO_REVIEWS_YET
    return f"{hotel.average_rating:.1f} / 5"


def _show_hotels(city_name: str, hotels: list[HotelSummary]) -> None:
    """Print the hotels of one city as a table."""
    console.print_heading(f"Hotels in {city_name}")
    rows = [[number, h.name, rating_text(h), h.review_count, format_rupees(h.lowest_price_paise)]
            for number, h in enumerate(hotels, start=1)]
    print_table(["No.", "Hotel", "Rating", "Reviews", "Lowest price"], rows)


def _choose_in_city(conn, session, city, hotels: list[HotelSummary]) -> HotelSummary | None:
    """Pick a hotel of the city. 'Ask AI' shows a suggestion and asks again. None = back."""
    labels = [h.name for h in hotels] + [ASK_AI, "Back to cities"]
    while True:
        choice = console.ask_choice("Hotel: ", labels)
        if choice < len(hotels):
            return hotels[choice]
        if choice > len(hotels):
            return None
        ask_ai_action(conn, session, city.id)


def pick_hotel(conn, session) -> HotelSummary | None:
    """Ask for a city, show its hotels, ask for a hotel. Returns None if the user goes back."""
    while True:
        cities = hotel_service.list_cities(conn, session.user)
        console.print_heading("Choose a city")
        index = console.ask_choice("City: ", [city.name for city in cities] + ["Back"])
        if index == len(cities):
            return None
        hotels = hotel_service.list_hotels(conn, session.user, cities[index].id)
        if not hotels:
            console.print_message(messages.NO_HOTELS_IN_CITY)
            continue
        _show_hotels(cities[index].name, hotels)
        chosen = _choose_in_city(conn, session, cities[index], hotels)
        if chosen is not None:
            return chosen
