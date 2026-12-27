"""The final bill (BRL-12, BRL-13, BRL-14). Pure functions; every number comes in as an input."""
from app.models.bill import Bill, BillInputs, BillingSettings
from app.rules import loyalty_rules
from app.utils.money import percent_of


def gross_amount(inputs: BillInputs) -> int:
    """Room charge + services + late charge."""
    return inputs.room_charge_paise + inputs.services_total_paise + inputs.late_charge_paise


def code_discount(gross_paise: int, percent: int) -> int:
    """The discount code takes its percent of the gross amount."""
    return percent_of(gross_paise, percent)


def calculate_bill(inputs: BillInputs, settings: BillingSettings) -> Bill:
    """gross - code - points = taxable amount; plus tax = final bill; minus advance = balance."""
    gross = gross_amount(inputs)
    discount = code_discount(gross, inputs.code_percent)
    after_code = gross - discount
    points_discount = min(inputs.points_used * settings.point_value_paise, after_code)
    taxable = after_code - points_discount
    tax = percent_of(taxable, settings.tax_percent)
    final_bill = taxable + tax
    earned = loyalty_rules.points_earned(final_bill, settings.spend_per_point_paise)
    return Bill(inputs.room_charge_paise, inputs.services_total_paise, inputs.late_charge_paise,
                gross, discount, inputs.points_used, points_discount, tax, final_bill,
                inputs.advance_paise, final_bill - inputs.advance_paise, earned)
