from datetime import datetime, timezone
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
import pytest_asyncio

from src.main import app
from src.api.dependencies import (
    get_current_user,
    get_user_service,
)
from src.core.exceptions import (
    NotFoundError,
    ForbiddenError,
)
from src.models import User, UserRole
from src.services.user_service import UserService


@pytest.fixture
def admin():

    return User(
        id=2,
        role=UserRole.ADMIN,
    )


@pytest.fixture
def example_user():

    return User(
        id=1,
        email="user@example.com",
        name="Test User",
        hashed_password="test-password-hash",
        role=UserRole.USER,
        created_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def mock_service(
    monkeypatch,
    admin,
    example_user,
):

    service = Mock(spec=UserService)

    service.list_users = AsyncMock(
        return_value=[example_user],
    )

    service.update_role = AsyncMock(
        return_value=example_user,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: admin,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_user_service,
        lambda: service,
    )

    return service


@pytest_asyncio.fixture
async def client(mock_service):

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        yield client


@pytest.mark.asyncio
async def test_admin_list_users(
    client,
    mock_service,
    admin,
):

    response = await client.get("/admin/users")

    assert response.status_code == 200

    users = response.json()

    assert len(users) == 1
    assert users[0]["id"] == 1
    assert "hashed_password" not in users[0]

    mock_service.list_users.assert_awaited_once_with(
        admin
    )


@pytest.mark.asyncio
async def test_admin_update_role(
    client,
    mock_service,
    example_user,
    admin,
):

    example_user.role = UserRole.ADMIN

    response = await client.put(
        "/admin/users/1/role",
        json={"role": "ADMIN"},
    )

    assert response.status_code == 200
    assert response.json()["role"] == "ADMIN"

    mock_service.update_role.assert_awaited_once_with(
        admin,
        1,
        UserRole.ADMIN,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "data",
    [
        {"role": "SUPERADMIN"},
        {"role": "ADMIN", "id": 999},
    ],
)
async def test_invalid_role_data(
    client,
    mock_service,
    data,
):

    response = await client.put(
        "/admin/users/1/role",
        json=data,
    )

    assert response.status_code == 422

    mock_service.update_role.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method, path, kwargs",
    [
        ("GET", "/admin/users", {}),
        (
            "PUT",
            "/admin/users/1/role",
            {"json": {"role": "ADMIN"}},
        ),
    ],
)
async def test_regular_user_forbidden(
    client,
    mock_service,
    monkeypatch,
    method,
    path,
    kwargs,
):

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: User(id=1, role=UserRole.USER),
    )

    response = await client.request(
        method,
        path,
        **kwargs,
    )

    assert response.status_code == 403

    mock_service.list_users.assert_not_awaited()
    mock_service.update_role.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method, path, kwargs",
    [
        ("GET", "/admin/users", {}),
        (
            "PUT",
            "/admin/users/1/role",
            {"json": {"role": "ADMIN"}},
        ),
    ],
)
async def test_admin_requires_authentication(
    client,
    mock_service,
    monkeypatch,
    method,
    path,
    kwargs,
):

    monkeypatch.delitem(
        app.dependency_overrides,
        get_current_user,
    )

    response = await client.request(
        method,
        path,
        **kwargs,
    )

    assert response.status_code == 401

    mock_service.list_users.assert_not_awaited()
    mock_service.update_role.assert_not_awaited()


@pytest.mark.asyncio
async def test_admin_user_not_found(
    client,
    mock_service,
):

    mock_service.update_role.side_effect = (
        NotFoundError("User not found")
    )

    response = await client.put(
        "/admin/users/999/role",
        json={"role": "ADMIN"},
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_admin_self_demotion(
    client,
    mock_service,
):

    mock_service.update_role.side_effect = (
        ForbiddenError(
            "Administrators cannot revoke their "
            "own administrator privileges"
        )
    )

    response = await client.put(
        "/admin/users/2/role",
        json={"role": "USER"},
    )

    assert response.status_code == 403
