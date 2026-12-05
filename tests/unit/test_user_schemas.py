from datetime import datetime, timezone

import httpx
import pytest

from fastapi import FastAPI
from pydantic import ValidationError

from src.api.error_handlers import (
    register_exception_handlers,
)
from src.api.schemas.user import (
    UserRegister,
    UserLogin,
    UserResponse,
    TokenResponse,
)
from src.models import User, UserRole


def valid_user_data():

    return {
        "email": "user@example.com",
        "password": "SecurePassword123",
        "name": "Test User",
    }


def test_valid_registration():

    data = UserRegister(
        email="  USER@EXAMPLE.COM  ",
        password="SecurePassword123",
        name="  Test User  ",
    )

    assert data.email == "user@example.com"
    assert data.name == "Test User"

    assert (
        data.password.get_secret_value()
        == "SecurePassword123"
    )


@pytest.mark.parametrize(
    "field, value",
    [
        ("email", "invalid-email"),
        ("password", "short"),
        ("password", "a" * 73),
        ("password", "я" * 37),
        ("name", "   "),
        ("name", "a" * 151),
        ("role", "ADMIN"),
        ("id", 100),
    ],
)
def test_invalid_registration(field, value):

    data = valid_user_data()

    data[field] = value

    with pytest.raises(ValidationError):
        UserRegister(**data)


def test_valid_login():

    data = UserLogin(
        email="USER@EXAMPLE.COM",
        password="SecurePassword123",
    )

    assert data.email == "user@example.com"


def test_login_forbids_extra_fields():

    with pytest.raises(ValidationError):

        UserLogin(
            email="user@example.com",
            password="SecurePassword123",
            role="ADMIN",
        )


def test_user_response_excludes_password():

    user = User(
        id=1,
        email="user@example.com",
        name="Test User",
        hashed_password="secret-password-hash",
        role=UserRole.USER,
        created_at=datetime.now(timezone.utc),
    )

    response = UserResponse.model_validate(user)

    data = response.model_dump(mode="json")

    assert data["id"] == 1
    assert data["role"] == "USER"

    assert "hashed_password" not in data
    assert "password" not in data


def test_token_response():

    response = TokenResponse(
        access_token="test-token",
    )

    assert response.token_type == "bearer"


@pytest.mark.asyncio
async def test_validation_does_not_expose_password():

    app = FastAPI()

    register_exception_handlers(app)

    @app.post("/register")
    async def register(data: UserRegister):
        return {"status": "ok"}

    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/register",
            json={
                "email": "user@example.com",
                "password": "abc123",
                "name": "Test User",
            },
        )

    assert response.status_code == 422

    assert "abc123" not in response.text

    for error in response.json()["detail"]:
        assert "input" not in error
        assert "ctx" not in error
