from app.ai import rule_based_suggester
from app.models.rating import OPTION_BUDGET, OPTION_OVERALL, HotelRatingStats


def stats(name, count, overall, price):
    return HotelRatingStats(1, name, count, overall, overall, price)


def test_rule_based_gives_the_top_ranked_hotel_with_the_label():
    result = rule_based_suggester.suggest(
        [stats("A", 1, 5.0, 100000), stats("B", 50, 4.6, 200000),
         stats("C", 100, 3.0, 150000)], OPTION_OVERALL)
    assert result.hotel_name == "B" and result.used_fallback is True
    assert result.label == "Suggestion (rule based)" and result.reason


def test_budget_option_picks_cheapest_good_hotel():
    result = rule_based_suggester.suggest(
        [stats("Cheap", 30, 4.0, 100000), stats("Rich", 30, 4.9, 900000)], OPTION_BUDGET)
    assert result.hotel_name == "Cheap"


def test_no_reviewed_hotels_gives_none():
    assert rule_based_suggester.suggest([stats("New", 0, None, 100000)], OPTION_OVERALL) is None
