"""First-run data: 7 cities, 28 hotels, 4 room types per hotel, 8 rooms per hotel (224 rooms)."""
import sqlite3

from app.repositories import hotel_repository, room_repository
from app.utils.money import rupees_to_paise

# City -> 4 hotel names, from the most expensive to the cheapest.
HOTELS_BY_CITY = {
    "Delhi": ["Grand Delhi Palace", "Connaught Residency", "Capital Comfort Inn", "Red Fort View Hotel"],
    "Mumbai": ["Marine Drive Grand", "Gateway Residency", "Juhu Beach Inn", "Bandra Boutique Hotel"],
    "Ahmedabad": ["Sabarmati Grand", "Heritage Pol House", "Riverfront Residency", "Kankaria Comfort Inn"],
    "Jaipur": ["Pink City Palace", "Amber Fort Residency", "Hawa Mahal Inn", "Rajputana Comfort"],
    "Kolkata": ["Howrah Bridge Grand", "Park Street Residency", "Victoria Inn", "Salt Lake Comfort"],
    "Chennai": ["Marina Beach Grand", "Mylapore Residency", "T Nagar Inn", "Egmore Comfort Hotel"],
    "Bangalore": ["Garden City Grand", "MG Road Residency", "Lalbagh Inn", "Indiranagar Comfort"],
}

# Price level of the 1st, 2nd, 3rd and 4th hotel of a city (percent of the base price).
HOTEL_PRICE_LEVELS = [150, 130, 115, 100]

# Room type, base price in rupees, floor. Two rooms of each type per hotel.
ROOM_TYPES = [("Standard", 2000, 1), ("Deluxe", 3000, 2), ("Premium", 4500, 3), ("Suite", 7000, 4)]
ROOMS_PER_TYPE = 2


def _price_paise(base_rupees: int, level_percent: int) -> int:
    """Price after the hotel level, rounded down to a multiple of Rs. 10."""
    rupees = base_rupees * level_percent // 100
    return rupees_to_paise(rupees // 10 * 10)


def _seed_hotel(conn: sqlite3.Connection, hotel_id: int, level_percent: int) -> None:
    """Add the 4 room types and 8 rooms of one hotel."""
    for type_name, base_rupees, floor in ROOM_TYPES:
        price = _price_paise(base_rupees, level_percent)
        room_type_id = room_repository.add_room_type(conn, hotel_id, type_name, price)
        for number in range(1, ROOMS_PER_TYPE + 1):
            room_repository.add_room(conn, hotel_id, room_type_id, f"{floor}0{number}", floor)


def seed(conn: sqlite3.Connection) -> None:
    """Save all cities, hotels, room types and rooms."""
    for city_name, hotel_names in HOTELS_BY_CITY.items():
        city_id = hotel_repository.add_city(conn, city_name)
        for hotel_name, level in zip(hotel_names, HOTEL_PRICE_LEVELS):
            hotel_id = hotel_repository.add_hotel(conn, city_id, hotel_name)
            _seed_hotel(conn, hotel_id, level)
