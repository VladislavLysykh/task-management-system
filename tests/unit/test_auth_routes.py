from datetime import datetime, timezone
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from src.main import app
from src.api.dependencies import get_user_service
from src.core.exceptions import ConflictError
from src.models import User, UserRole
from src.services.user_service import UserService

from types import SimpleNamespace

from pydantic import SecretStr

from src.core import security
from src.core.exceptions import AuthenticationError

@pytest.fixture
def mock_service(monkeypatch):

    service = Mock(spec=UserService)

    service.register = AsyncMock(
        return_value=User(
            id=1,
            email="user@example.com",
            name="Test User",
            hashed_password="test-password-hash",
            role=UserRole.USER,
            created_at=datetime.now(timezone.utc),
        )
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_user_service,
        lambda: service,
    )

    return service


def registration_data():

    return {
        "email": "user@example.com",
        "password": "SecurePassword123",
        "name": "Test User",
    }


@pytest.mark.asyncio
async def test_register_success(mock_service):

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/auth/register",
            json=registration_data(),
        )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == 1
    assert data["email"] == "user@example.com"
    assert data["role"] == "USER"

    assert "password" not in data
    assert "hashed_password" not in data

    mock_service.register.assert_awaited_once_with(
        email="user@example.com",
        password="SecurePassword123",
        name="Test User",
    )


@pytest.mark.asyncio
async def test_register_duplicate(mock_service):

    mock_service.register.side_effect = ConflictError(
        "Email already registered"
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/auth/register",
            json=registration_data(),
        )

    assert response.status_code == 409

    assert response.json() == {
        "detail": "Email already registered"
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field, value",
    [
        ("email", "invalid-email"),
        ("password", "123"),
        ("role", "ADMIN"),
    ],
)
async def test_register_invalid_data(
    mock_service,
    field,
    value,
):

    data = registration_data()
    data[field] = value

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/auth/register",
            json=data,
        )

    assert response.status_code == 422

    mock_service.register.assert_not_awaited()
@pytest.fixture
def test_token(monkeypatch):

    settings = SimpleNamespace(
        jwt_secret=SecretStr("a" * 64),
        jwt_algorithm="HS256",
        jwt_expire_minutes=30,
    )

    monkeypatch.setattr(
        security,
        "get_settings",
        lambda: settings,
    )

    return security.create_access_token(1)


@pytest.mark.asyncio
async def test_login_success(mock_service):

    mock_service.login = AsyncMock(
        return_value="test-access-token"
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/auth/login",
            json={
                "email": "user@example.com",
                "password": "SecurePassword123",
            },
        )

    assert response.status_code == 200

    assert response.json() == {
        "access_token": "test-access-token",
        "token_type": "bearer",
    }

    mock_service.login.assert_awaited_once_with(
        email="user@example.com",
        password="SecurePassword123",
    )


@pytest.mark.asyncio
async def test_login_wrong_credentials(mock_service):

    mock_service.login = AsyncMock(
        side_effect=AuthenticationError(
            "Invalid email or password"
        )
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/auth/login",
            json={
                "email": "user@example.com",
                "password": "WrongPassword",
            },
        )

    assert response.status_code == 401

    assert response.json() == {
        "detail": "Invalid email or password"
    }

    assert response.headers[
        "WWW-Authenticate"
    ] == "Bearer"


@pytest.mark.asyncio
async def test_login_invalid_data(mock_service):

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/auth/login",
            json={
                "email": "invalid-email",
                "password": "SecurePassword123",
            },
        )

    assert response.status_code == 422

    mock_service.login.assert_not_awaited()


@pytest.mark.asyncio
async def test_profile_success(
    mock_service,
    test_token,
):

    mock_service.get_user_by_id = AsyncMock(
        return_value=User(
            id=1,
            email="user@example.com",
            name="Test User",
            hashed_password="test-password-hash",
            role=UserRole.USER,
            created_at=datetime.now(timezone.utc),
        )
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.get(
            "/auth/profile",
            headers={
                "Authorization": f"Bearer {test_token}"
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == 1
    assert data["email"] == "user@example.com"
    assert data["role"] == "USER"

    assert "password" not in data
    assert "hashed_password" not in data

    mock_service.get_user_by_id.assert_awaited_once_with(1)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer invalid-token"},
    ],
)
async def test_profile_invalid_authentication(
    mock_service,
    test_token,
    headers,
):

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.get(
            "/auth/profile",
            headers=headers,
        )

    assert response.status_code == 401

    mock_service.get_user_by_id.assert_not_awaited()


@pytest.mark.asyncio
async def test_profile_user_not_found(
    mock_service,
    test_token,
):

    mock_service.get_user_by_id = AsyncMock(
        side_effect=AuthenticationError(
            "User not found"
        )
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.get(
            "/auth/profile",
            headers={
                "Authorization": f"Bearer {test_token}"
            },
        )

    assert response.status_code == 401
