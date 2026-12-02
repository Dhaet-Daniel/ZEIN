"""Consistent JSON error envelope for the ZEIN API.

Every failure response uses the same shape so the dashboard and any future
clients can render errors uniformly::

    {
      "error": {
        "status": 404,
        "code": "NOT_FOUND",
        "message": "Dataset not found",
        "details": {...} | null,
        "path": "/api/v1/datasets/unknown",
        "timestamp": "2026-12-02T18:00:00Z"
      }
    }
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.utils import utc_now

logger = logging.getLogger("zein.errors")

_STATUS_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    500: "INTERNAL_ERROR",
}


def _envelope(
    request: Request,
    status: int,
    code: str,
    message: str,
    details: object | None = None,
) -> JSONResponse:
    error: dict[str, object] = {
        "status": status,
        "code": code,
        "message": message,
        "path": request.url.path,
        "timestamp": utc_now(),
    }
    if details is not None:
        error["details"] = details
    return JSONResponse(status_code=status, content={"error": error})


def _split_detail(detail: object) -> tuple[str | None, str | None, object | None]:
    """Return (code, message, details) from a FastAPI exception detail."""
    if isinstance(detail, dict):
        code = detail.get("code")
        message = detail.get("message")
        rest = {
            key: value
            for key, value in detail.items()
            if key not in {"code", "message"}
        }
        return (
            str(code) if code else None,
            str(message) if message else None,
            rest or None,
        )
    if isinstance(detail, list):
        return None, "Request validation failed", detail
    if isinstance(detail, str) and detail:
        return None, detail, None
    return None, None, None


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    status = exc.status_code
    base_code = _STATUS_CODES.get(status, "HTTP_ERROR")
    code, message, details = _split_detail(exc.detail)
    response = _envelope(
        request,
        status,
        code or base_code,
        message or base_code.replace("_", " ").title(),
        details,
    )
    if exc.headers:
        response.headers.update(exc.headers)
    return response


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    return _envelope(
        request,
        422,
        "VALIDATION_ERROR",
        "Request validation failed",
        jsonable_encoder(exc.errors()),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return _envelope(
        request,
        500,
        "INTERNAL_ERROR",
        "An unexpected error occurred. Please retry or contact the platform administrator.",
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)
