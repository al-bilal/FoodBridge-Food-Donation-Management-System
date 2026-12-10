"""Translate domain exceptions into consistent JSON error responses.

Every error the API returns has the same shape::

    {"error": {"code": "insufficient_quantity", "message": "...", "field": "quantity",
               "details": []}}

The status code is chosen by walking the exception's class hierarchy (its MRO), so
a new ``ConflictError`` subclass automatically becomes a 409 without touching
this module.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from types import MappingProxyType
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from foodbridge.domain.exceptions import (
    AuthenticationError,
    ConfigurationError,
    ConflictError,
    FoodBridgeError,
    NotFoundError,
    PermissionDeniedError,
    StorageError,
    TooManyAttemptsError,
    ValidationError,
)

logger = logging.getLogger("foodbridge.api")

STATUS_BY_ERROR: Mapping[type[FoodBridgeError], int] = MappingProxyType(
    {
        ValidationError: 422,
        AuthenticationError: 401,
        PermissionDeniedError: 403,
        NotFoundError: 404,
        ConflictError: 409,
        TooManyAttemptsError: 429,
        StorageError: 503,
        ConfigurationError: 500,
        FoodBridgeError: 400,
    }
)

#: Headers added to every API response (see also ``foodbridge.api.routing``).
API_HEADERS: Mapping[str, str] = MappingProxyType(
    {
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "same-origin",
        "X-Frame-Options": "DENY",
    }
)

_FIELD_LABELS = {
    "missing": "This field is required.",
    "extra_forbidden": "This field is not allowed.",
    "int_parsing": "Enter a whole number.",
    "int_type": "Enter a whole number.",
    "int_from_float": "Enter a whole number.",
    "date_from_datetime_parsing": "Enter a valid date (YYYY-MM-DD).",
    "date_parsing": "Enter a valid date (YYYY-MM-DD).",
    "date_type": "Enter a valid date (YYYY-MM-DD).",
    "string_too_long": "This value is too long.",
    "string_type": "Enter text.",
    "json_invalid": "The request body is not valid JSON.",
}


def status_for(error: FoodBridgeError) -> int:
    """The HTTP status for an exception: the entry of its nearest mapped ancestor."""
    for cls in type(error).__mro__:
        if cls in STATUS_BY_ERROR:
            return STATUS_BY_ERROR[cls]
    return 400


def error_response(
    status: int,
    code: str,
    message: str,
    *,
    field: str | None = None,
    details: Sequence[Mapping[str, Any]] = (),
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = {"error": {"code": code, "message": message, "field": field, "details": list(details)}}
    return JSONResponse(body, status_code=status, headers={**API_HEADERS, **(headers or {})})


async def handle_domain_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, FoodBridgeError)
    status = status_for(exc)
    headers: dict[str, str] = {}
    if isinstance(exc, StorageError | ConfigurationError):
        # Logged in full for the operator; the user gets a calm, generic message.
        logger.error("%s: %s", type(exc).__name__, exc.message)
        return error_response(
            status,
            exc.code,
            "The service is temporarily unable to reach its data. Please try again shortly.",
        )
    if isinstance(exc, TooManyAttemptsError):
        headers["Retry-After"] = str(exc.retry_after_seconds)
    return error_response(status, exc.code, exc.message, field=exc.field, headers=headers)


def _location(loc: Sequence[Any]) -> str:
    parts = [str(part) for part in loc if part not in ("body", "query", "path")]
    return ".".join(parts)


async def handle_request_validation(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    details: list[dict[str, str]] = []
    for problem in exc.errors():
        details.append(
            {
                "field": _location(problem.get("loc", ())),
                "message": _FIELD_LABELS.get(
                    problem.get("type", ""), str(problem.get("msg", "Invalid value."))
                ),
            }
        )
    if not details:
        return error_response(422, "validation_error", "The request is not valid.")
    field, message = details[0]["field"], details[0]["message"]
    if field:
        message = f"{field.replace('_', ' ').capitalize()}: {message}"
    return error_response(422, "validation_error", message, field=field or None, details=details)


async def handle_http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    messages = {404: "This address does not exist.", 405: "This method is not allowed here."}
    code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
    message = messages.get(exc.status_code, str(exc.detail))
    return error_response(exc.status_code, code, message, headers=exc.headers)


async def handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error", exc_info=exc)
    return error_response(
        500, "internal_error", "Something went wrong on our side. Please try again."
    )


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(FoodBridgeError, handle_domain_error)
    app.add_exception_handler(RequestValidationError, handle_request_validation)
    app.add_exception_handler(StarletteHTTPException, handle_http_error)
    app.add_exception_handler(Exception, handle_unexpected)
