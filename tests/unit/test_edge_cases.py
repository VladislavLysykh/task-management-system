from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, Mock

import httpx
import jwt
import pytest

from sqlalchemy.exc import SQLAlchemyError

from src import main
from src.core import security
from src.utils.unit_of_work import UnitOfWork


# ==========================================
# SECURITY
# ==========================================


@pytest.mark.parametrize(
    "user_id",
    [
        0,
        -1,
        2147483648,
    ],
)
def test_invalid_token_user_id(user_id):

    with pytest.raises(ValueError):

        security.create_access_token(user_id)


@pytest.mark.parametrize(
    "subject",
    [
        "",
        "abc",
        "１２３",
        "12345678901",
        "0",
        "2147483648",
    ],
)
def test_invalid_token_subject(subject):

    settings = security.get_settings()

    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": subject,
            "iat": now,
            "exp": now + timedelta(minutes=30),
        },
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(
        security.InvalidAccessTokenError
    ):

        security.decode_access_token(token)


def test_invalid_password_hash():

    result = security.verify_password(
        "SecurePassword123!",
        "invalid-bcrypt-hash",
    )

    assert result is False


def test_invalid_unicode_password():

    result = security.verify_password(
        "\ud800",
        "invalid-bcrypt-hash",
    )

    assert result is False


# ==========================================
# UNIT OF WORK
# ==========================================


@pytest.mark.asyncio
async def test_commit_failure_causes_rollback():

    session = AsyncMock()

    session.commit.side_effect = RuntimeError(
        "Forced commit failure"
    )

    with pytest.raises(
        RuntimeError,
        match="Forced commit failure",
    ):

        async with UnitOfWork(
            session_factory=lambda: session
        ):

            pass

    session.commit.assert_awaited_once()

    session.rollback.assert_awaited_once()

    session.close.assert_awaited_once()


# ==========================================
# APPLICATION
# ==========================================


@pytest.mark.asyncio
async def test_root_endpoint():

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(
            app=main.app
        ),
        base_url="http://test",
    ) as client:

        response = await client.get("/")

    assert response.status_code == 200

    assert response.json() == {
        "application": main.settings.app_name,
        "version": main.settings.app_version,
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error",
    [
        SQLAlchemyError("Database error"),
        OSError("Connection refused"),
    ],
)
async def test_health_database_unavailable(
    monkeypatch,
    error,
):

    engine = Mock()

    engine.connect.side_effect = error

    monkeypatch.setattr(
        main,
        "engine",
        engine,
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(
            app=main.app
        ),
        base_url="http://test",
    ) as client:

        response = await client.get("/health")

    assert response.status_code == 503

    assert response.json() == {
        "detail": "Database unavailable"
    }
