import pytest

from app.errors import ValidationError
from app.utils.security import hash_password, verify_password


def test_hash_is_not_the_password():
    password_hash, salt = hash_password("Secret123")
    assert "Secret123" not in password_hash
    assert password_hash != "Secret123"
    assert salt


def test_same_password_gives_different_hash_and_salt():
    first = hash_password("Secret123")
    second = hash_password("Secret123")
    assert first[0] != second[0]
    assert first[1] != second[1]


def test_verify_right_password():
    password_hash, salt = hash_password("Secret123")
    assert verify_password("Secret123", password_hash, salt) is True


def test_verify_wrong_password():
    password_hash, salt = hash_password("Secret123")
    assert verify_password("secret123", password_hash, salt) is False
    assert verify_password("Secret1234", password_hash, salt) is False


def test_verify_empty_password_is_false():
    password_hash, salt = hash_password("Secret123")
    assert verify_password("", password_hash, salt) is False


def test_verify_broken_salt_is_false():
    password_hash, _ = hash_password("Secret123")
    assert verify_password("Secret123", password_hash, "not-hex") is False


def test_hash_empty_password_refused():
    with pytest.raises(ValidationError):
        hash_password("")
