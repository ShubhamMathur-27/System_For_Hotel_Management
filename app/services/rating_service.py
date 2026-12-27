"""Rating numbers per hotel of a city (used by the AI suggestion)."""
import sqlite3

from app.models.rating import HotelRatingStats
from app.models.user import User
from app.repositories import feedback_repository
from app.rules import permission_rules

COMMENTS_PER_HOTEL = 3


def _stats_from_row(conn: sqlite3.Connection, row: sqlite3.Row) -> HotelRatingStats:
    """One hotel's numbers, with its newest comments."""
    comments = feedback_repository.list_recent_comments(conn, row["hotel_id"], COMMENTS_PER_HOTEL)
    return HotelRatingStats(row["hotel_id"], row["name"], row["review_count"],
                            row["average_overall"], row["average_cleanliness"],
                            row["lowest_price_paise"], comments)


def city_stats(conn: sqlite3.Connection, user: User | None, city_id: int) -> list[HotelRatingStats]:
    """Rating numbers of every active hotel in the city."""
    permission_rules.require_area(user, permission_rules.AREA_SEARCH)
    return [_stats_from_row(conn, row)
            for row in feedback_repository.list_hotel_rating_rows(conn, city_id)]
