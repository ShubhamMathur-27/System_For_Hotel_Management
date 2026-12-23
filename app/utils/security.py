"""Password hashing with a random salt (standard library only)."""
import hashlib
import hmac
import secrets

from app import messages
from app.errors import ValidationError

_ITERATIONS = 200_000
_SALT_BYTES = 16


def _hash_with_salt(password: str, salt: bytes) -> str:
    """Return the PBKDF2 hash of the password as hex text."""
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return digest.hex()


def hash_password(password: str) -> tuple[str, str]:
    """Return (hash, salt) as hex text. A new random salt is used every time."""
    if not password:
        raise ValidationError(messages.EMPTY_INPUT)
    salt = secrets.token_bytes(_SALT_BYTES)
    return _hash_with_salt(password, salt), salt.hex()


def verify_password(password: str, stored_hash: str, stored_salt: str) -> bool:
    """True if the password matches the saved hash and salt."""
    if not password:
        return False
    try:
        salt = bytes.fromhex(stored_salt)
    except ValueError:
        return False
    return hmac.compare_digest(_hash_with_salt(password, salt), stored_hash)
