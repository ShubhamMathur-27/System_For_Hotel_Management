from datetime import date

import pytest

from app.errors import ValidationError
from app.utils import validators as v

SQL_TEXT = "' OR 1=1 --"


def test_name_good_and_cleaned():
    assert v.validate_name("  Ravi   Kumar ") == "Ravi Kumar"
    assert v.validate_name("Anne-Marie O'Neil Jr.") == "Anne-Marie O'Neil Jr."


@pytest.mark.parametrize("text", ["", " ", "A", "R2D2", "12345", "...", "-Ravi", SQL_TEXT, "A" * 61, None])
def test_name_bad(text):
    with pytest.raises(ValidationError):
        v.validate_name(text)


def test_phone_good():
    assert v.validate_phone(" 9876543210 ") == "9876543210"


@pytest.mark.parametrize("text", ["98765", "0987654321", "5876543210", "+919876543210",
                                  "98765 43210", "98765432101", "abcdefghij", "", None, SQL_TEXT])
def test_phone_bad(text):
    with pytest.raises(ValidationError):
        v.validate_phone(text)


def test_email_good_is_lower_case():
    assert v.validate_email("Ravi.K@Example.COM") == "ravi.k@example.com"


@pytest.mark.parametrize("text", ["", "ravi", "ravi@", "@example.com", "ravi@example", "a b@example.com",
                                  "a@b.c", SQL_TEXT, "x" * 100 + "@example.com"])
def test_email_bad(text):
    with pytest.raises(ValidationError):
        v.validate_email(text)


def test_username_good_is_lower_case():
    assert v.validate_username("Ravi_K1") == "ravi_k1"


@pytest.mark.parametrize("text", ["abc", "a" * 21, "has space", "bad-name", "", None, SQL_TEXT])
def test_username_bad(text):
    with pytest.raises(ValidationError):
        v.validate_username(text)


@pytest.mark.parametrize("text", ["abcdefg1", "a" * 63 + "1", "Pass word1"])
def test_password_good(text):
    assert v.validate_password(text) == text


@pytest.mark.parametrize("text", ["abcdef1", "a" * 64 + "1", "abcdefgh", "12345678", "", None])
def test_password_bad(text):
    with pytest.raises(ValidationError):
        v.validate_password(text)


def test_password_not_trimmed():
    assert v.validate_password(" abcdefg1 ") == " abcdefg1 "


@pytest.mark.parametrize("value, expected", [(1, 1), (5, 5), ("3", 3), (" 4 ", 4)])
def test_rating_good(value, expected):
    assert v.validate_rating(value) == expected


@pytest.mark.parametrize("value", [0, 6, -1, "abc", "", "4.5", None, True, SQL_TEXT])
def test_rating_bad(value):
    with pytest.raises(ValidationError):
        v.validate_rating(value)


def test_date():
    assert v.validate_date("2026-12-25") == date(2026, 12, 25)
    with pytest.raises(ValidationError):
        v.validate_date("2026-02-30")


def test_text_good_and_trimmed():
    assert v.validate_text("  hello  ", 10) == "hello"


def test_text_empty_rules():
    with pytest.raises(ValidationError):
        v.validate_text("   ", 10)
    assert v.validate_text("   ", 10, allow_empty=True) == ""


def test_text_length_limits():
    assert v.validate_text("a" * 200, 200) == "a" * 200
    with pytest.raises(ValidationError):
        v.validate_text("a" * 201, 200)


def test_text_rejects_control_characters():
    with pytest.raises(ValidationError):
        v.validate_text("hello\x00world", 50)


def test_sql_text_is_just_text_for_free_fields():
    assert v.validate_text(SQL_TEXT, 50) == SQL_TEXT   # safe because SQL always uses ? parameters
