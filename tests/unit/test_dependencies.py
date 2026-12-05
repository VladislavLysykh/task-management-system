from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from fastapi import FastAPI

from src.api import dependencies
from src.api.dependencies import (
    CurrentUserDep,
    AdminUserDep,
    get_user_service,
)
from src.api.error_handlers import (
    register_exception_handlers,
)
from src.core.exceptions import AuthenticationError
from src.core.security import InvalidAccessTokenError
from src.models import User, UserRole
from src.services.user_service import UserService


@pytest.fixture
def setup_app(monkeypatch):

    app = FastAPI()

    register_exception_handlers(app)

    service = Mock(spec=UserService)

    service.get_user_by_id = AsyncMock(
        return_value=User(
            id=1,
            role=UserRole.USER,
        )
    )

    app.dependency_overrides[get_user_service] = (
        lambda: service
    )

    def mock_decode(token):

        if token != "valid-token":
            raise InvalidAccessTokenError(
                "Invalid token"
            )

        return 1

    monkeypatch.setattr(
        dependencies,
        "decode_access_token",
        mock_decode,
    )

    @app.get("/protected")
    async def protected(user: CurrentUserDep):

        return {
            "id": user.id,
            "role": user.role.value,
        }

    @app.get("/admin")
    async def admin(user: AdminUserDep):

        return {
            "id": user.id,
            "role": user.role.value,
        }

    return app, service


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Basic test"},
        {"Authorization": "Bearer invalid-token"},
    ],
)
async def test_invalid_authentication(
    setup_app,
    headers,
):

    app, service = setup_app

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.get(
            "/protected",
            headers=headers,
        )

    assert response.status_code == 401

    assert response.headers[
        "WWW-Authenticate"
    ] == "Bearer"

    service.get_user_by_id.assert_not_awaited()


@pytest.mark.asyncio
async def test_authenticated_user(setup_app):

    app, service = setup_app

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.get(
            "/protected",
            headers={
                "Authorization": "Bearer valid-token"
            },
        )

    assert response.status_code == 200

    assert response.json() == {
        "id": 1,
        "role": "USER",
    }

    service.get_user_by_id.assert_awaited_once_with(1)


@pytest.mark.asyncio
async def test_user_no_longer_exists(setup_app):

    app, service = setup_app

    service.get_user_by_id.side_effect = (
        AuthenticationError("User not found")
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.get(
            "/protected",
            headers={
                "Authorization": "Bearer valid-token"
            },
        )

    assert response.status_code == 401


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role, expected_status",
    [
        (UserRole.USER, 403),
        (UserRole.ADMIN, 200),
    ],
)
async def test_admin_access(
    setup_app,
    role,
    expected_status,
):

    app, service = setup_app

    service.get_user_by_id.return_value = User(
        id=1,
        role=role,
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.get(
            "/admin",
            headers={
                "Authorization": "Bearer valid-token"
            },
        )

    assert response.status_code == expected_status


@pytest.mark.asyncio
async def test_role_change_takes_effect(setup_app):

    app, service = setup_app

    headers = {
        "Authorization": "Bearer valid-token"
    }

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        service.get_user_by_id.return_value = User(
            id=1,
            role=UserRole.ADMIN,
        )

        response = await client.get(
            "/admin",
            headers=headers,
        )

        assert response.status_code == 200

        service.get_user_by_id.return_value = User(
            id=1,
            role=UserRole.USER,
        )

        response = await client.get(
            "/admin",
            headers=headers,
        )

        assert response.status_code == 403

    assert service.get_user_by_id.await_count == 2
