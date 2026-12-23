"""Lets the user pick a city and then a hotel. Used by every task that needs one hotel."""
from app import messages
from app.models.hotel import HotelSummary
from app.services import hotel_service
from app.utils import console
from app.utils.money import format_rupees
from app.utils.table_printer import print_table


def rating_text(hotel: HotelSummary) -> str:
    """'4.5 / 5' or 'No reviews yet'."""
    if hotel.average_rating is None:
        return messages.NO_REVIEWS_YET
    return f"{hotel.average_rating:.1f} / 5"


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
        console.print_heading(f"Hotels in {cities[index].name}")
        rows = [[number, h.name, rating_text(h), h.review_count, format_rupees(h.lowest_price_paise)]
                for number, h in enumerate(hotels, start=1)]
        print_table(["No.", "Hotel", "Rating", "Reviews", "Lowest price"], rows)
        choice = console.ask_choice("Hotel: ", [h.name for h in hotels] + ["Back to cities"])
        if choice < len(hotels):
            return hotels[choice]
