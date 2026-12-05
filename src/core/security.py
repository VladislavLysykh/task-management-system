from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from jwt.exceptions import InvalidTokenError

from src.core.config import get_settings


class InvalidAccessTokenError(ValueError):
    pass


def hash_password(password: str) -> str:
    password_bytes = password.encode("utf-8")

    if len(password) < 8:
        raise ValueError(
            "Password must contain at least 8 characters"
        )

    if len(password_bytes) > 72:
        raise ValueError(
            "Password must not exceed 72 bytes"
        )

    hashed_password = bcrypt.hashpw(
        password_bytes,
        bcrypt.gensalt(),
    )

    return hashed_password.decode("ascii")


def verify_password(
    password: str,
    hashed_password: str,
) -> bool:

    try:
        password_bytes = password.encode("utf-8")

        if len(password_bytes) > 72:
            return False

        return bcrypt.checkpw(
            password_bytes,
            hashed_password.encode("ascii"),
        )

    except (ValueError, UnicodeError):
        return False


def create_access_token(user_id: int) -> str:

    if not 1 <= user_id <= 2147483647:
        raise ValueError("Invalid user ID")

    settings = get_settings()

    now = datetime.now(timezone.utc)

    expires_at = now + timedelta(
        minutes=settings.jwt_expire_minutes
    )

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": expires_at,
    }

    return jwt.encode(
        payload,
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> int:

    settings = get_settings()

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            options={
                "require": ["sub", "iat", "exp"],
            },
        )

        subject = payload["sub"]

        if (
            not isinstance(subject, str)
            or not subject.isascii()
            or not subject.isdecimal()
            or len(subject) > 10
        ):
            raise InvalidAccessTokenError(
                "Invalid token subject"
            )

        user_id = int(subject)

        if not 1 <= user_id <= 2147483647:
            raise InvalidAccessTokenError(
                "Invalid token subject"
            )

        return user_id

    except InvalidTokenError as exc:
        raise InvalidAccessTokenError(
            "Invalid or expired access token"
        ) from exc
