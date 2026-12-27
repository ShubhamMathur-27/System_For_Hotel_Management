"""Fair hotel ranking (rules section 15). A weighted (Bayesian) average, so that one 5-star review
cannot beat fifty good ones. Pure functions: no database, no printing."""
from app.models.rating import (OPTION_BUDGET, OPTION_CLEANLINESS, OPTION_OVERALL, HotelRatingStats,
                               RankedHotel)

CONFIDENCE = 5               # "m": how many reviews count as much as the city average
DEFAULT_CITY_AVERAGE = 3.5   # used when a city has no reviews at all
MIN_BUDGET_SCORE = 3.5       # a "low budget" hotel must have at least this overall score


def weighted_score(average: float | None, review_count: int, city_average: float) -> float:
    """score = v/(v+m) x R + m/(v+m) x C. With no reviews the score is the city average."""
    if review_count == 0 or average is None:
        return city_average
    weight = review_count / (review_count + CONFIDENCE)
    return weight * average + (1 - weight) * city_average


def _average_of(stats: HotelRatingStats, option: str) -> float | None:
    """The hotel's average for the rating that the option is about."""
    return stats.average_cleanliness if option == OPTION_CLEANLINESS else stats.average_overall


def city_average(hotels: list[HotelRatingStats], option: str) -> float:
    """Average of all reviews of the city's hotels (3.5 if there are none)."""
    rated = [h for h in hotels if _average_of(h, option) is not None]
    reviews = sum(h.review_count for h in rated)
    if reviews == 0:
        return DEFAULT_CITY_AVERAGE
    return sum(_average_of(h, option) * h.review_count for h in rated) / reviews


def _scored(hotels: list[HotelRatingStats], option: str) -> list[RankedHotel]:
    """Hotels that have reviews, each with its weighted score for the option."""
    base = city_average(hotels, option)
    return [RankedHotel(h, weighted_score(_average_of(h, option), h.review_count, base))
            for h in hotels if h.review_count > 0]


def _best_score_order(item: RankedHotel) -> tuple:
    """Highest score first; a tie goes to the lower price, then the name A-Z."""
    return (-item.score, item.stats.lowest_price_paise, item.stats.name)


def _budget_order(item: RankedHotel) -> tuple:
    """Lowest price first; a tie goes to the name A-Z."""
    return (item.stats.lowest_price_paise, item.stats.name)


def rank_hotels(hotels: list[HotelRatingStats], option: str) -> list[RankedHotel]:
    """Hotels with reviews, best first for the option. Empty if no hotel has a review."""
    if option not in (OPTION_OVERALL, OPTION_CLEANLINESS, OPTION_BUDGET):
        raise ValueError(f"Unknown option: {option}")
    if option != OPTION_BUDGET:
        return sorted(_scored(hotels, option), key=_best_score_order)
    overall = _scored(hotels, OPTION_OVERALL)
    good_enough = [item for item in overall if item.score >= MIN_BUDGET_SCORE]
    if not good_enough:
        return sorted(overall, key=_best_score_order)
    return sorted(good_enough, key=_budget_order)
