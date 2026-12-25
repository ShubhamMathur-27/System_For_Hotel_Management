"""The no-double-booking rule (BRL-01). The check-out day is free for the next guest."""
from datetime import date


def stays_overlap(new_in: date, new_out: date, old_in: date, old_out: date) -> bool:
    """True if two stays of the SAME room share at least one night."""
    return new_in < old_out and new_out > old_in
