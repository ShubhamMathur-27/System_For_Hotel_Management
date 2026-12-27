"""Looking at cities and hotels. Any logged-in role may do this."""
import sqlite3

from app import messages
from app.errors import NotFoundError
from app.models.hotel import City, HotelSummary
from app.models.user import User
from app.repositories import hotel_repository
from app.rules import permission_rules


def list_cities(conn: sqlite3.Connection, user: User | None) -> list[City]:
    """All cities."""
    permission_rules.require_area(user, permission_rules.AREA_SEARCH)
    return [City.from_row(row) for row in hotel_repository.list_cities(conn)]


def list_hotels(conn: sqlite3.Connection, user: User | None, city_id: int) -> list[HotelSummary]:
    """Active hotels of a city with rating, review count and lowest price."""
    permission_rules.require_area(user, permission_rules.AREA_SEARCH)
    if hotel_repository.find_city(conn, city_id) is None:
        raise NotFoundError(messages.CITY_NOT_FOUND)
    return [HotelSummary.from_row(row) for row in hotel_repository.list_hotel_summaries(conn, city_id)]
