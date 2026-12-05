import httpx
import pytest

from fastapi import FastAPI

from src.api.error_handlers import (
    register_exception_handlers,
)
from src.core.exceptions import (
    ApplicationError,
    AuthenticationError,
    ForbiddenError,
    NotFoundError,
    ConflictError,
    ValidationError,
)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "exception_class, expected_status",
    [
        (AuthenticationError, 401),
        (ForbiddenError, 403),
        (NotFoundError, 404),
        (ConflictError, 409),
        (ValidationError, 422),
        (ApplicationError, 500),
    ],
)
async def test_application_error_handler(
    exception_class,
    expected_status,
):

    app = FastAPI()

    register_exception_handlers(app)

    @app.get("/test")
    async def test_route():
        raise exception_class("Test error")

    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.get("/test")

    assert response.status_code == expected_status

    if expected_status == 500:
        assert response.json() == {
            "detail": "Internal server error"
        }

    else:
        assert response.json() == {
            "detail": "Test error"
        }

    if expected_status == 401:
        assert response.headers[
            "WWW-Authenticate"
        ] == "Bearer"
