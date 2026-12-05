import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from src.core.exceptions import (
    ApplicationError,
    AuthenticationError,
    ForbiddenError,
    NotFoundError,
    ConflictError,
    ValidationError,
)
from fastapi.exceptions import RequestValidationError

logger = logging.getLogger(__name__)


ERROR_STATUS_CODES = {
    AuthenticationError: 401,
    ForbiddenError: 403,
    NotFoundError: 404,
    ConflictError: 409,
    ValidationError: 422,
}


async def application_error_handler(
    request: Request,
    exc: ApplicationError,
) -> JSONResponse:

    status_code = ERROR_STATUS_CODES.get(
        type(exc),
        500,
    )

    headers = {}

    if status_code == 401:
        headers["WWW-Authenticate"] = "Bearer"

    if status_code == 500:
        logger.error(
            "Unhandled application error: %s",
            type(exc).__name__,
        )

        detail = "Internal server error"

    else:
        detail = str(exc)

    return JSONResponse(
        status_code=status_code,
        content={"detail": detail},
        headers=headers,
    )

async def request_validation_error_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:

    errors = [
        {
            "type": error["type"],
            "loc": error["loc"],
            "msg": error["msg"],
        }
        for error in exc.errors()
    ]

    return JSONResponse(
        status_code=422,
        content={"detail": errors},
    )

def register_exception_handlers(app: FastAPI) -> None:

    app.add_exception_handler(
        ApplicationError,
        application_error_handler,
    )

    app.add_exception_handler(
        RequestValidationError,
        request_validation_error_handler,
    )
