class DomainError(Exception):
    """A business-rule failure that is safe to show to the caller."""

    status = {"NOT_FOUND": 404, "UNAUTHENTICATED": 401, "EMAIL_TAKEN": 409, "RATE_LIMITED": 429, "FORBIDDEN": 403, "CONFLICT": 409}

    def __init__(self, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.code, self.message, self.details = code, message, details or {}

    @property
    def http_status(self) -> int:
        return self.status.get(self.code, 422)

    def __str__(self) -> str:
        return f"{self.code}: {self.message}"
