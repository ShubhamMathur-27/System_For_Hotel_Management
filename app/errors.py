"""Our own error types. Each one carries a message that is safe to show to the user."""


class AppError(Exception):
    """Base class for all errors we raise on purpose."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ValidationError(AppError):
    """The user typed something that is not allowed."""


class PermissionDenied(AppError):
    """The user's role is not allowed to do this."""


class NotFoundError(AppError):
    """The record the user asked for does not exist."""


class BusinessRuleError(AppError):
    """The input is fine, but a business rule says no."""


class AiError(AppError):
    """The AI helper failed (no internet, too slow, bad answer). We then use the fallback."""
