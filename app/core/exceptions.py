"""
Centralized exception handlers.
"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DatabaseError, MissingGreenlet

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def _json_safe(value):
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            return repr(value)
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(item) for item in value]
    return value


def _base_error_payload(request: Request, detail):
    return {
        "detail": _json_safe(detail),
        "request_id": getattr(request.state, "request_id", None),
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Register API-wide exception handlers."""

    settings = get_settings()

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content=_base_error_payload(request, exc.detail),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content=_base_error_payload(request, exc.errors()),
        )

    @app.exception_handler(ResponseValidationError)
    async def response_validation_exception_handler(request: Request, exc: ResponseValidationError):
        logger.exception("response_validation_error path=%s", request.url.path)
        detail = exc.errors() if settings.DEBUG else "Response validation failed"
        return JSONResponse(
            status_code=500,
            content=_base_error_payload(request, detail),
        )

    @app.exception_handler(MissingGreenlet)
    async def missing_greenlet_exception_handler(request: Request, exc: MissingGreenlet):
        logger.exception("missing_greenlet_error path=%s", request.url.path)
        return JSONResponse(
            status_code=500,
            content=_base_error_payload(
                request,
                "Async relationship loading error. Query must eagerly load required relations.",
            ),
        )

    @app.exception_handler(DatabaseError)
    async def database_exception_handler(request: Request, exc: DatabaseError):
        logger.exception("database_error path=%s", request.url.path)
        detail = str(exc) if settings.DEBUG else "Database operation failed"
        return JSONResponse(
            status_code=500,
            content=_base_error_payload(request, detail),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("unhandled_exception path=%s", request.url.path)
        detail = str(exc) if settings.DEBUG else "Internal server error"
        return JSONResponse(
            status_code=500,
            content=_base_error_payload(request, detail),
        )
