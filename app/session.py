"""Remembers who is logged in while the app runs."""
from app.models.user import User


class Session:
    """Holds the logged-in user (or None). One Session is made at start-up and passed to menus."""

    def __init__(self) -> None:
        self.user: User | None = None

    def log_in(self, user: User) -> None:
        """Remember this user as logged in."""
        self.user = user

    def log_out(self) -> None:
        """Forget the logged-in user."""
        self.user = None

    @property
    def is_logged_in(self) -> bool:
        """True if someone is logged in."""
        return self.user is not None
