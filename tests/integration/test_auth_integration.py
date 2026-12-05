from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
import pytest

from sqlalchemy import text

from src.core import security


USER_DATA = {
    "email": "integration@example.com",
    "password": "SecurePassword123!",
    "name": "Integration User",
}


async def register_user(client, data=None):

    response = await client.post(
        "/auth/register",
        json=USER_DATA if data is None else data,
    )

    assert response.status_code == 200, response.text

    return response.json()


async def login_user(client):

    response = await client.post(
        "/auth/login",
        json={
            "email": USER_DATA["email"],
            "password": USER_DATA["password"],
        },
    )

    assert response.status_code == 200, response.text

    return response.json()["access_token"]


@pytest.mark.asyncio
async def test_registration(client, test_engine):

    user = await register_user(client)

    assert user["id"] > 0
    assert user["email"] == USER_DATA["email"]
    assert user["name"] == USER_DATA["name"]
    assert user["role"] == "USER"

    assert "password" not in user
    assert "hashed_password" not in user

    async with test_engine.connect() as connection:

        result = await connection.execute(
            text(
                "SELECT email, hashed_password, role "
                "FROM users WHERE id = :user_id"
            ),
            {"user_id": user["id"]},
        )

        row = result.mappings().one()

    assert row["email"] == USER_DATA["email"]
    assert row["role"] == "USER"

    assert row["hashed_password"] != USER_DATA["password"]

    assert bcrypt.checkpw(
        USER_DATA["password"].encode("utf-8"),
        row["hashed_password"].encode("ascii"),
    )


@pytest.mark.asyncio
async def test_duplicate_registration(
    client,
    test_engine,
):

    await register_user(client)

    response = await client.post(
        "/auth/register",
        json={
            **USER_DATA,
            "email": "INTEGRATION@EXAMPLE.COM",
        },
    )

    assert response.status_code == 409

    assert response.json() == {
        "detail": "Email already registered"
    }

    async with test_engine.connect() as connection:

        count = await connection.scalar(
            text("SELECT count(*) FROM users")
        )

    assert count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field, value",
    [
        ("email", "invalid-email"),
        ("password", "123"),
        ("role", "ADMIN"),
    ],
)
async def test_invalid_registration(
    client,
    test_engine,
    field,
    value,
):

    data = USER_DATA.copy()
    data[field] = value

    response = await client.post(
        "/auth/register",
        json=data,
    )

    assert response.status_code == 422

    async with test_engine.connect() as connection:

        count = await connection.scalar(
            text("SELECT count(*) FROM users")
        )

    assert count == 0


@pytest.mark.asyncio
async def test_login_and_profile(client):

    registered_user = await register_user(client)

    token = await login_user(client)

    assert security.decode_access_token(token) == (
        registered_user["id"]
    )

    response = await client.get(
        "/auth/profile",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200

    profile = response.json()

    assert profile == registered_user

    assert "password" not in profile
    assert "hashed_password" not in profile


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "email, password",
    [
        (
            "integration@example.com",
            "WrongPassword123!",
        ),
        (
            "unknown@example.com",
            "SecurePassword123!",
        ),
    ],
)
async def test_invalid_credentials(
    client,
    email,
    password,
):

    await register_user(client)

    response = await client.post(
        "/auth/login",
        json={
            "email": email,
            "password": password,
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
async def test_profile_without_token(client):

    response = await client.get("/auth/profile")

    assert response.status_code == 401

    assert response.headers[
        "WWW-Authenticate"
    ] == "Bearer"


@pytest.mark.asyncio
async def test_forged_token(client):

    user = await register_user(client)

    now = datetime.now(timezone.utc)

    forged_token = jwt.encode(
        {
            "sub": str(user["id"]),
            "iat": now,
            "exp": now + timedelta(minutes=30),
        },
        "incorrect-secret-key" * 4,
        algorithm="HS256",
    )

    response = await client.get(
        "/auth/profile",
        headers={
            "Authorization": f"Bearer {forged_token}"
        },
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_expired_token(client):

    user = await register_user(client)

    settings = security.get_settings()

    now = datetime.now(timezone.utc)

    expired_token = jwt.encode(
        {
            "sub": str(user["id"]),
            "iat": now - timedelta(minutes=60),
            "exp": now - timedelta(minutes=30),
        },
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    response = await client.get(
        "/auth/profile",
        headers={
            "Authorization": f"Bearer {expired_token}"
        },
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_token_for_nonexistent_user(client):

    token = security.create_access_token(999999)

    response = await client.get(
        "/auth/profile",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 401
