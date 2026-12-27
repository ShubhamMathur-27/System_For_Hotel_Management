"""Login and logout."""
import sqlite3

from app import messages
from app.errors import BusinessRuleError
from app.models.user import User
from app.repositories import user_repository
from app.services import audit_service, settings_service
from app.utils.security import verify_password
from app.utils.validators import validate_text

USERNAME_TYPED_MAX = 50


class LoginAttempts:
    """Counts wrong logins on one visit to the login screen."""

    def __init__(self, max_attempts: int) -> None:
        self.max_attempts = max_attempts
        self.failures = 0

    def record_failure(self) -> None:
        """Count one wrong attempt."""
        self.failures += 1

    @property
    def is_locked(self) -> bool:
        """True when the allowed number of wrong attempts is used up."""
        return self.failures >= self.max_attempts


def new_login_attempts(conn: sqlite3.Connection) -> LoginAttempts:
    """Start a fresh counter using the max_login_attempts setting."""
    return LoginAttempts(settings_service.get_int(conn, "max_login_attempts"))


def _fail(conn, attempts: LoginAttempts, username: str, user_id: int | None,
          reason: str, message: str) -> None:
    """Count the failure, write it to the audit log (never the password), and raise."""
    attempts.record_failure()
    audit_service.log_action(conn, user_id, username, "LOGIN_FAILED", reason)
    raise BusinessRuleError(message)


def login(conn: sqlite3.Connection, username: str, password: str,
          attempts: LoginAttempts) -> User:
    """Check the username and password and return the User.
    Wrong username and wrong password give the same message."""
    username = validate_text(username, USERNAME_TYPED_MAX)
    if not password:
        validate_text(password, 1)  # raises the "cannot be empty" message
    row = user_repository.find_by_username(conn, username)
    password_ok = row is not None and verify_password(password, row["password_hash"], row["salt"])
    if not password_ok:
        _fail(conn, attempts, username, None, "wrong username or password", messages.LOGIN_FAILED)
    if not row["is_active"]:
        _fail(conn, attempts, username, row["id"], "disabled account", messages.LOGIN_DISABLED)
    audit_service.log_action(conn, row["id"], row["username"], "LOGIN")
    return User.from_row(row)


def logout(conn: sqlite3.Connection, user: User) -> None:
    """Write the logout to the audit log."""
    audit_service.log_action(conn, user.id, user.username, "LOGOUT")
