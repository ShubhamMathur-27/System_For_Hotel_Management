import pytest

from app.models.bill import BillInputs, BillingSettings
from app.rules import billing_rules
from app.rules.billing_rules import calculate_bill

SETTINGS = BillingSettings(tax_percent=12, point_value_paise=100, spend_per_point_paise=10000)


def rupees(amount):
    return amount * 100


def inputs(room=0, services=0, late=0, advance=0, code=0, points=0):
    return BillInputs(rupees(room), rupees(services), rupees(late), rupees(advance), code, points)


def test_ac08_full_example():
    bill = calculate_bill(inputs(room=10000, services=500, advance=2000, code=10), SETTINGS)
    assert bill.gross_paise == rupees(10500)
    assert bill.code_discount_paise == rupees(1050)
    assert bill.tax_paise == rupees(1134)
    assert bill.final_bill_paise == rupees(10584)
    assert bill.balance_paise == rupees(8584)


def test_no_code_no_services():
    bill = calculate_bill(inputs(room=5000, advance=500), SETTINGS)
    assert (bill.code_discount_paise, bill.services_total_paise) == (0, 0)
    assert bill.final_bill_paise == rupees(5600)
    assert bill.balance_paise == rupees(5100)


def test_late_charge_is_part_of_gross_and_of_the_code_base():
    bill = calculate_bill(inputs(room=3000, late=750, code=10), SETTINGS)
    assert bill.gross_paise == rupees(3750)
    assert bill.code_discount_paise == rupees(375)


def test_points_reduce_the_amount_before_tax():
    bill = calculate_bill(inputs(room=1000, points=100), SETTINGS)       # 100 points = Rs. 100
    assert bill.points_discount_paise == rupees(100)
    assert bill.tax_paise == rupees(108)
    assert bill.final_bill_paise == rupees(1008)


def test_points_can_never_make_the_bill_negative():
    bill = calculate_bill(inputs(room=100, points=5000), SETTINGS)
    assert bill.points_discount_paise == rupees(100)
    assert bill.final_bill_paise == 0


def test_negative_balance_when_advance_is_bigger_than_the_bill():
    bill = calculate_bill(inputs(room=1000, advance=2000), SETTINGS)
    assert bill.final_bill_paise == rupees(1120)
    assert bill.balance_paise == -rupees(880)


def test_tax_rounds_half_up():
    bill = calculate_bill(BillInputs(1005, 0, 0, 0, 0, 0), SETTINGS)     # 120.6 paise -> 121
    assert bill.tax_paise == 121
    assert bill.final_bill_paise == 1126


def test_zero_bill_earns_no_points():
    bill = calculate_bill(inputs(), SETTINGS)
    assert bill.final_bill_paise == 0 and bill.points_earned == 0


def test_points_earned_from_final_bill_before_advance():
    bill = calculate_bill(inputs(room=10000, services=500, advance=2000, code=10), SETTINGS)
    assert bill.points_earned == 105                    # floor(10,584 / 100)


def test_hundred_percent_code():
    bill = calculate_bill(inputs(room=1000, code=100), SETTINGS)
    assert bill.final_bill_paise == 0


def test_helper_functions():
    assert billing_rules.gross_amount(inputs(room=1, services=2, late=3)) == rupees(6)
    assert billing_rules.code_discount(rupees(1000), 10) == rupees(100)
