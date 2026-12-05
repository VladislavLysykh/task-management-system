from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest
from pydantic import SecretStr

from src.core import security


TEST_SECRET = "a" * 64


@pytest.fixture(autouse=True)
def mock_settings(monkeypatch):

    settings = SimpleNamespace(
        jwt_secret=SecretStr(TEST_SECRET),
        jwt_algorithm="HS256",
        jwt_expire_minutes=30,
    )

    monkeypatch.setattr(
        security,
        "get_settings",
        lambda: settings,
    )


def test_password_hashing():

    password = "SecurePassword123"

    hashed = security.hash_password(password)

    assert hashed != password
    assert security.verify_password(password, hashed)


def test_wrong_password():

    hashed = security.hash_password("CorrectPassword")

    assert not security.verify_password(
        "WrongPassword",
        hashed,
    )


def test_random_salt():

    password = "SecurePassword123"

    first_hash = security.hash_password(password)
    second_hash = security.hash_password(password)

    assert first_hash != second_hash


@pytest.mark.parametrize(
    "password",
    ["short", "a" * 73, "я" * 37],
)
def test_invalid_password_length(password):

    with pytest.raises(ValueError):
        security.hash_password(password)


def test_create_and_decode_token():

    token = security.create_access_token(user_id=1)

    assert security.decode_access_token(token) == 1


def test_invalid_token():

    with pytest.raises(
        security.InvalidAccessTokenError
    ):
        security.decode_access_token("invalid-token")


def test_expired_token():

    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": "1",
            "iat": now - timedelta(minutes=60),
            "exp": now - timedelta(minutes=30),
        },
        TEST_SECRET,
        algorithm="HS256",
    )

    with pytest.raises(
        security.InvalidAccessTokenError
    ):
        security.decode_access_token(token)


def test_wrong_signature():

    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": "1",
            "iat": now,
            "exp": now + timedelta(minutes=30),
        },
        "b" * 64,
        algorithm="HS256",
    )

    with pytest.raises(
        security.InvalidAccessTokenError
    ):
        security.decode_access_token(token)


def test_missing_expiration():

    token = jwt.encode(
        {
            "sub": "1",
            "iat": datetime.now(timezone.utc),
        },
        TEST_SECRET,
        algorithm="HS256",
    )

    with pytest.raises(
        security.InvalidAccessTokenError
    ):
        security.decode_access_token(token)
