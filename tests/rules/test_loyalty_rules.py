import pytest

from app.errors import ValidationError
from app.rules import loyalty_rules

SPEND = 10000        # Rs. 100 = 1 point


@pytest.mark.parametrize("final_rupees,points", [(0, 0), (99, 0), (100, 1), (199, 1), (200, 2), (10584, 105)])
def test_points_earned_whole_hundreds_only(final_rupees, points):
    assert loyalty_rules.points_earned(final_rupees * 100, SPEND) == points


def test_negative_bill_earns_nothing():
    assert loyalty_rules.points_earned(-500, SPEND) == 0


def test_max_points_is_the_smaller_of_balance_and_bill():
    assert loyalty_rules.max_points_usable(50, 100000, 100) == 50           # balance is the limit
    assert loyalty_rules.max_points_usable(5000, 100000, 100) == 1000       # bill is the limit
    assert loyalty_rules.max_points_usable(0, 100000, 100) == 0
    assert loyalty_rules.max_points_usable(50, 0, 100) == 0


def test_check_points_accepts_zero_and_the_maximum():
    loyalty_rules.check_points(0, 10)
    loyalty_rules.check_points(10, 10)


@pytest.mark.parametrize("points", [11, 1000])
def test_check_points_too_many(points):
    with pytest.raises(ValidationError):
        loyalty_rules.check_points(points, 10)


@pytest.mark.parametrize("points", [-1, "5", 2.5, True])
def test_check_points_wrong_type_or_negative(points):
    with pytest.raises(ValidationError):
        loyalty_rules.check_points(points, 10)
