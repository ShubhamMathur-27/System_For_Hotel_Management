import pytest

from app.models.rating import (OPTION_BUDGET, OPTION_CLEANLINESS, OPTION_OVERALL, HotelRatingStats)
from app.rules import rating_rules


def stats(name, count, overall, clean=None, price=300000, hotel_id=0):
    return HotelRatingStats(hotel_id, name, count, overall, clean if clean is not None else overall, price)


def names(ranked):
    return [item.stats.name for item in ranked]


# ---------- the weighted score (BRL / rules section 15) ----------

def test_ac12_one_five_star_review_does_not_beat_fifty_good_ones():
    a = rating_rules.weighted_score(5.0, 1, 3.5)
    b = rating_rules.weighted_score(4.6, 50, 3.5)
    assert round(a, 2) == 3.75 and round(b, 2) == 4.5
    assert b > a


def test_no_reviews_gives_the_city_average():
    assert rating_rules.weighted_score(None, 0, 3.8) == 3.8


def test_many_reviews_get_close_to_their_own_average():
    assert abs(rating_rules.weighted_score(4.0, 1000, 3.0) - 4.0) < 0.01


def test_city_average_is_the_average_of_all_reviews_of_the_city():
    hotels = [stats("A", 1, 5.0), stats("B", 3, 3.0)]
    assert rating_rules.city_average(hotels, OPTION_OVERALL) == 3.5          # (5 + 3*3) / 4


def test_city_average_without_any_review_is_3_5():
    assert rating_rules.city_average([stats("A", 0, None)], OPTION_OVERALL) == 3.5
    assert rating_rules.city_average([], OPTION_OVERALL) == 3.5


# ---------- ranking ----------

def test_best_overall_uses_the_weighted_score():
    ranked = rating_rules.rank_hotels(
        [stats("OneStar5", 1, 5.0), stats("Many4.6", 50, 4.6), stats("Few3", 4, 3.0)], OPTION_OVERALL)
    assert names(ranked) == ["Many4.6", "OneStar5", "Few3"]


def test_hotels_without_reviews_are_not_ranked():
    ranked = rating_rules.rank_hotels([stats("New", 0, None), stats("Old", 2, 4.0)], OPTION_OVERALL)
    assert names(ranked) == ["Old"]
    assert rating_rules.rank_hotels([stats("New", 0, None)], OPTION_OVERALL) == []


def test_cleanliness_uses_the_cleanliness_ratings():
    clean = rating_rules.rank_hotels(
        [stats("Nice", 20, 4.9, clean=3.0), stats("Spotless", 20, 3.5, clean=4.9)], OPTION_CLEANLINESS)
    assert names(clean) == ["Spotless", "Nice"]
    overall = rating_rules.rank_hotels(
        [stats("Nice", 20, 4.9, clean=3.0), stats("Spotless", 20, 3.5, clean=4.9)], OPTION_OVERALL)
    assert names(overall) == ["Nice", "Spotless"]


def test_ties_go_to_the_lower_price_then_the_name():
    ranked = rating_rules.rank_hotels(
        [stats("Zeta", 10, 4.0, price=200000), stats("Alpha", 10, 4.0, price=300000),
         stats("Beta", 10, 4.0, price=200000)], OPTION_OVERALL)
    assert names(ranked) == ["Beta", "Zeta", "Alpha"]


def test_budget_picks_the_cheapest_hotel_with_a_good_enough_score():
    ranked = rating_rules.rank_hotels(
        [stats("CheapBad", 30, 2.0, price=100000),             # cheap but score is below 3.5
         stats("CheapGood", 30, 4.0, price=200000),
         stats("Pricey", 30, 4.9, price=900000)], OPTION_BUDGET)
    assert names(ranked)[0] == "CheapGood"


def test_budget_exactly_at_3_5_qualifies():
    ranked = rating_rules.rank_hotels([stats("Edge", 1000, 3.5, price=100000),
                                       stats("Top", 1000, 4.9, price=500000)], OPTION_BUDGET)
    assert names(ranked)[0] == "Edge"


def test_budget_with_no_good_hotel_falls_back_to_the_best_score():
    ranked = rating_rules.rank_hotels(
        [stats("Meh", 50, 3.0, price=100000), stats("Worse", 50, 2.0, price=50000)], OPTION_BUDGET)
    assert names(ranked)[0] == "Meh"


def test_budget_ties_on_price_go_to_the_name():
    ranked = rating_rules.rank_hotels(
        [stats("Zed", 20, 4.0, price=200000), stats("Abc", 20, 4.0, price=200000)], OPTION_BUDGET)
    assert names(ranked) == ["Abc", "Zed"]


def test_unknown_option_is_refused():
    with pytest.raises(ValueError):
        rating_rules.rank_hotels([stats("A", 1, 4.0)], "luxury")
