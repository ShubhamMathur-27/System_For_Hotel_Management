"""Plain data for ratings, ranking and the hotel suggestion."""
from dataclasses import dataclass, field

OPTION_OVERALL = "overall"
OPTION_CLEANLINESS = "cleanliness"
OPTION_BUDGET = "budget"
ALL_OPTIONS = (OPTION_OVERALL, OPTION_BUDGET, OPTION_CLEANLINESS)
OPTION_TITLES = {
    OPTION_OVERALL: "Best overall",
    OPTION_BUDGET: "Best for low budget",
    OPTION_CLEANLINESS: "Best by cleanliness",
}


@dataclass
class HotelRatingStats:
    """What the guests said about one hotel, plus its lowest price."""
    hotel_id: int
    name: str
    review_count: int
    average_overall: float | None          # None = no reviews yet
    average_cleanliness: float | None
    lowest_price_paise: int
    recent_comments: list[str] = field(default_factory=list)


@dataclass
class RankedHotel:
    """A hotel with the weighted score used for the chosen option."""
    stats: HotelRatingStats
    score: float


@dataclass
class Suggestion:
    """The answer shown to the user. used_fallback is True for the rule-based answer."""
    hotel_name: str
    reason: str
    used_fallback: bool
    label: str
    note: str = ""          # why the rule-based answer was used (empty for AI answers)
