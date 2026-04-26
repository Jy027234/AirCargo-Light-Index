"""Granular exception handling with structured error responses."""
from fastapi import Request
from fastapi.responses import JSONResponse


class AppException(Exception):
    status_code: int = 500
    code: str = "INTERNAL_ERROR"
    message: str = "Internal server error"

    def __init__(self, message: str | None = None, details: dict | None = None):
        if message:
            self.message = message
        self.details = details or {}


class ValidationError(AppException):
    status_code = 422
    code = "VALIDATION_ERROR"
    message = "Validation failed"


class ResourceNotFoundError(AppException):
    status_code = 404
    code = "NOT_FOUND"
    message = "Resource not found"


class LLMServiceUnavailable(AppException):
    status_code = 503
    code = "LLM_UNAVAILABLE"
    message = "LLM service unavailable, fallback used"


class LLMTimeoutError(AppException):
    status_code = 504
    code = "LLM_TIMEOUT"
    message = "LLM request timed out"


class LLMRateLimitError(AppException):
    status_code = 429
    code = "LLM_RATE_LIMIT"
    message = "LLM rate limit exceeded, please retry later"


class LLMContentFilterError(AppException):
    status_code = 422
    code = "LLM_CONTENT_FILTER"
    message = "Content blocked by LLM safety filter"


class ParseError(AppException):
    status_code = 422
    code = "PARSE_ERROR"
    message = "Failed to parse input file"


class ParseTimeoutError(AppException):
    status_code = 504
    code = "PARSE_TIMEOUT"
    message = "File parsing timed out"


class DatabaseError(AppException):
    status_code = 500
    code = "DATABASE_ERROR"
    message = "Database operation failed"


class ConflictError(AppException):
    status_code = 409
    code = "CONFLICT"
    message = "Resource conflict"


def register_exception_handlers(app):
    """Attach global exception handlers to FastAPI app."""

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "code": exc.code,
                "message": exc.message,
                "details": getattr(exc, "details", {}),
            },
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred",
                "details": {"error": str(exc)},
            },
        )
