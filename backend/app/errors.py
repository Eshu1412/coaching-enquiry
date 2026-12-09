"""Custom API exception classes for uniform JSON error handling."""

from app.schemas import ErrorDetailItem


class AppAPIError(Exception):
    """Application-level HTTP error rendered into the standard JSON error envelope."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        details: list[ErrorDetailItem] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details
