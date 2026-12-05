import asyncio

from collections.abc import Callable

from src.core.exceptions import (
    AuthenticationError,
    ConflictError,
    ValidationError,
)
from src.core.security import (
    hash_password,
    verify_password,
    create_access_token,
)
from src.interfaces.repositories import DuplicateEmailError
from src.interfaces.unit_of_work import IUnitOfWork
from src.models import User, UserRole

from src.core.exceptions import ForbiddenError, NotFoundError

class UserService:

    def __init__(
        self,
        uow_factory: Callable[[], IUnitOfWork],
    ):
        self.uow_factory = uow_factory

    async def register(
        self,
        email: str,
        password: str,
        name: str,
    ) -> User:

        email = email.strip().lower()
        name = name.strip()

        try:
            hashed_password = await asyncio.to_thread(
                hash_password,
                password,
            )

        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        try:
            async with self.uow_factory() as uow:

                existing_user = (
                    await uow.users.get_by_email(email)
                )

                if existing_user is not None:
                    raise ConflictError(
                        "Email already registered"
                    )

                user = User(
                    email=email,
                    hashed_password=hashed_password,
                    name=name,
                    role=UserRole.USER,
                )

                user = await uow.users.create(user)

        except DuplicateEmailError as exc:
            raise ConflictError(
                "Email already registered"
            ) from exc

        return user

    async def login(
        self,
        email: str,
        password: str,
    ) -> str:

        email = email.strip().lower()

        async with self.uow_factory() as uow:

            user = await uow.users.get_by_email(email)

        if user is None:

            await asyncio.to_thread(
                hash_password,
                "dummy-authentication-password",
            )

            raise AuthenticationError(
                "Invalid email or password"
            )

        password_is_valid = await asyncio.to_thread(
            verify_password,
            password,
            user.hashed_password,
        )

        if not password_is_valid:
            raise AuthenticationError(
                "Invalid email or password"
            )

        return create_access_token(user.id)

    async def get_user_by_id(
        self,
        user_id: int,
    ) -> User:

        async with self.uow_factory() as uow:

            user = await uow.users.get_by_id(user_id)

            if user is None:
                raise AuthenticationError(
                    "User not found"
                )

        return user

    @staticmethod
    def _require_admin(actor: User) -> None:

        if actor.role != UserRole.ADMIN:
            raise ForbiddenError(
                "Administrator privileges required"
            )

    async def list_users(
        self,
        actor: User,
    ) -> list[User]:

        self._require_admin(actor)

        async with self.uow_factory() as uow:

            users = await uow.users.list_all()

        return users

    async def update_role(
        self,
        actor: User,
        user_id: int,
        role: UserRole,
    ) -> User:

        self._require_admin(actor)

        if not isinstance(role, UserRole):
            raise ValidationError("Invalid user role")

        if (
            actor.id == user_id
            and role != UserRole.ADMIN
        ):
            raise ForbiddenError(
                "Administrators cannot revoke "
                "their own administrator privileges"
            )

        async with self.uow_factory() as uow:

            user = await uow.users.get_by_id(
                user_id
            )

            if user is None:
                raise NotFoundError(
                    "User not found"
                )

            user.role = role

            user = await uow.users.update(user)

        return user
