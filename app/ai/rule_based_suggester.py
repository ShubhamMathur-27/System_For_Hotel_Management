"""The always-working suggestion, used when the AI is off, slow or wrong."""
from app import messages
from app.models.rating import OPTION_TITLES, HotelRatingStats, Suggestion
from app.rules import rating_rules


def suggest(hotels: list[HotelRatingStats], option: str) -> Suggestion | None:
    """The best hotel by the rating rules, or None if no hotel has reviews."""
    ranked = rating_rules.rank_hotels(hotels, option)
    if not ranked:
        return None
    best = ranked[0]
    reason = (f"{OPTION_TITLES[option]}: weighted score {best.score:.2f} from "
              f"{best.stats.review_count} review(s).")
    return Suggestion(best.stats.name, reason, True, messages.AI_RULE_LABEL)
