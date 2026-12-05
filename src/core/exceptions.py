class ApplicationError(Exception):
    """Base exception for application errors."""


class AuthenticationError(ApplicationError):
    """Authentication failed."""


class ForbiddenError(ApplicationError):
    """Insufficient permissions."""


class NotFoundError(ApplicationError):
    """Requested resource was not found."""


class ConflictError(ApplicationError):
    """Conflict with existing application data."""


class ValidationError(ApplicationError):
    """Business validation failed."""
