from datetime import date

from app.rules.overlap_rules import stays_overlap


def d(day):
    return date(2026, 3, day)


def test_ac01_back_to_back_is_allowed():           # booked 10->13, new 13->15
    assert stays_overlap(d(13), d(15), d(10), d(13)) is False


def test_ac02_overlapping_night_is_refused():      # booked 10->13, new 12->14
    assert stays_overlap(d(12), d(14), d(10), d(13)) is True


def test_new_stay_inside_old_one():
    assert stays_overlap(d(11), d(12), d(10), d(13)) is True


def test_new_stay_around_old_one():
    assert stays_overlap(d(9), d(15), d(10), d(13)) is True


def test_same_dates():
    assert stays_overlap(d(10), d(13), d(10), d(13)) is True


def test_new_stay_ends_when_old_starts():
    assert stays_overlap(d(8), d(10), d(10), d(13)) is False


def test_far_apart():
    assert stays_overlap(d(1), d(3), d(10), d(13)) is False
