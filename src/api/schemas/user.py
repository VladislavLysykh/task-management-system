from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    SecretStr,
    StringConstraints,
    field_validator,
)

from src.models.enums import UserRole


UserName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=150,
    ),
]


class UserCredentials(BaseModel):

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: SecretStr

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value):

        if isinstance(value, str):
            return value.strip().lower()

        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:

        value = value.lower()

        if len(value) > 255:
            raise ValueError(
                "Email must not exceed 255 characters"
            )

        return value

    @field_validator("password")
    @classmethod
    def validate_password_size(
        cls,
        value: SecretStr,
    ) -> SecretStr:

        password = value.get_secret_value()

        if not password:
            raise ValueError(
                "Password must not be empty"
            )

        if len(password.encode("utf-8")) > 72:
            raise ValueError(
                "Password must not exceed 72 bytes"
            )

        return value


class UserRegister(UserCredentials):

    name: UserName

    @field_validator("password")
    @classmethod
    def validate_password_length(
        cls,
        value: SecretStr,
    ) -> SecretStr:

        if len(value.get_secret_value()) < 8:
            raise ValueError(
                "Password must contain at least 8 characters"
            )

        return value


class UserLogin(UserCredentials):
    pass


class UserResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True,
    )

    id: int
    email: EmailStr
    name: str
    role: UserRole
    created_at: datetime


class TokenResponse(BaseModel):

    access_token: str
    token_type: Literal["bearer"] = "bearer"

class UserRoleUpdate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    role: UserRole
