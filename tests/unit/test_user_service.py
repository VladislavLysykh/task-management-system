from unittest.mock import AsyncMock, MagicMock, Mock

import pytest

from sqlalchemy.exc import IntegrityError

from src.core.exceptions import (
    AuthenticationError,
    ConflictError,
)
from src.interfaces.repositories import DuplicateEmailError
from src.models import User, UserRole
from src.repositories.user_repo import UserRepository
from src.services import user_service
from src.services.user_service import UserService
from src.core.exceptions import ForbiddenError, NotFoundError

@pytest.fixture
def setup_service(monkeypatch):

    uow = MagicMock()

    uow.__aenter__.return_value = uow
    uow.__aexit__.return_value = False

    uow.users = AsyncMock()

    monkeypatch.setattr(
        user_service,
        "hash_password",
        Mock(return_value="test-password-hash"),
    )

    monkeypatch.setattr(
        user_service,
        "verify_password",
        Mock(return_value=True),
    )

    monkeypatch.setattr(
        user_service,
        "create_access_token",
        Mock(return_value="test-access-token"),
    )

    service = UserService(lambda: uow)

    return service, uow


@pytest.fixture
def existing_user():

    return User(
        id=1,
        email="user@example.com",
        name="Test User",
        hashed_password="test-password-hash",
        role=UserRole.USER,
    )


@pytest.mark.asyncio
async def test_register_user(setup_service):

    service, uow = setup_service

    uow.users.get_by_email.return_value = None

    async def create(user):
        user.id = 1
        return user

    uow.users.create.side_effect = create

    user = await service.register(
        email=" USER@EXAMPLE.COM ",
        password="SecurePassword123",
        name=" Test User ",
    )

    assert user.id == 1
    assert user.email == "user@example.com"
    assert user.name == "Test User"
    assert user.role == UserRole.USER
    assert user.hashed_password == "test-password-hash"

    uow.users.create.assert_awaited_once()


@pytest.mark.asyncio
async def test_duplicate_email(
    setup_service,
    existing_user,
):

    service, uow = setup_service

    uow.users.get_by_email.return_value = existing_user

    with pytest.raises(ConflictError):

        await service.register(
            email="user@example.com",
            password="SecurePassword123",
            name="Test User",
        )

    uow.users.create.assert_not_awaited()


@pytest.mark.asyncio
async def test_concurrent_registration_conflict(
    setup_service,
):

    service, uow = setup_service

    uow.users.get_by_email.return_value = None

    uow.users.create.side_effect = DuplicateEmailError()

    with pytest.raises(ConflictError):

        await service.register(
            email="user@example.com",
            password="SecurePassword123",
            name="Test User",
        )


@pytest.mark.asyncio
async def test_successful_login(
    setup_service,
    existing_user,
):

    service, uow = setup_service

    uow.users.get_by_email.return_value = existing_user

    token = await service.login(
        email="user@example.com",
        password="SecurePassword123",
    )

    assert token == "test-access-token"

    user_service.create_access_token.assert_called_once_with(1)


@pytest.mark.asyncio
@pytest.mark.parametrize("user_exists", [True, False])
async def test_invalid_credentials(
    setup_service,
    existing_user,
    user_exists,
):

    service, uow = setup_service

    uow.users.get_by_email.return_value = (
        existing_user if user_exists else None
    )

    user_service.verify_password.return_value = False

    with pytest.raises(
        AuthenticationError,
        match="Invalid email or password",
    ):

        await service.login(
            email="user@example.com",
            password="WrongPassword",
        )

    user_service.create_access_token.assert_not_called()


@pytest.mark.asyncio
async def test_get_user_by_id(
    setup_service,
    existing_user,
):

    service, uow = setup_service

    uow.users.get_by_id.return_value = existing_user

    user = await service.get_user_by_id(1)

    assert user.id == 1

    uow.users.get_by_id.assert_awaited_once_with(1)


@pytest.mark.asyncio
async def test_user_not_found(setup_service):

    service, uow = setup_service

    uow.users.get_by_id.return_value = None

    with pytest.raises(AuthenticationError):

        await service.get_user_by_id(999)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "constraint, expected_exception",
    [
        ("users_email_key", DuplicateEmailError),
        ("users_pkey", IntegrityError),
    ],
)
async def test_repository_integrity_error(
    constraint,
    expected_exception,
    existing_user,
):

    session = MagicMock()
    session.flush = AsyncMock()

    original = Exception("Database error")
    original.sqlstate = "23505"

    cause = Exception("Constraint violation")
    cause.constraint_name = constraint

    original.__cause__ = cause

    session.flush.side_effect = IntegrityError(
        "INSERT",
        {},
        original,
    )

    repository = UserRepository(session)

    with pytest.raises(expected_exception):

        await repository.create(existing_user)
@pytest.mark.asyncio
async def test_admin_list_users(
    setup_service,
    existing_user,
):

    service, uow = setup_service

    admin = User(id=2, role=UserRole.ADMIN)

    uow.users.list_all.return_value = [
        existing_user
    ]

    users = await service.list_users(admin)

    assert users == [existing_user]

    uow.users.list_all.assert_awaited_once()


@pytest.mark.asyncio
async def test_regular_user_cannot_list_users(
    setup_service,
):

    service, uow = setup_service

    actor = User(id=1, role=UserRole.USER)

    with pytest.raises(ForbiddenError):

        await service.list_users(actor)

    uow.users.list_all.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role",
    [UserRole.USER, UserRole.ADMIN],
)
async def test_admin_update_role(
    setup_service,
    existing_user,
    role,
):

    service, uow = setup_service

    admin = User(id=2, role=UserRole.ADMIN)

    uow.users.get_by_id.return_value = existing_user
    uow.users.update.return_value = existing_user

    user = await service.update_role(
        admin,
        1,
        role,
    )

    assert user.role == role

    uow.users.update.assert_awaited_once_with(
        existing_user
    )


@pytest.mark.asyncio
async def test_admin_cannot_demote_self(
    setup_service,
):

    service, uow = setup_service

    admin = User(id=2, role=UserRole.ADMIN)

    with pytest.raises(ForbiddenError):

        await service.update_role(
            admin,
            2,
            UserRole.USER,
        )

    uow.users.update.assert_not_awaited()


@pytest.mark.asyncio
async def test_update_role_user_not_found(
    setup_service,
):

    service, uow = setup_service

    admin = User(id=2, role=UserRole.ADMIN)

    uow.users.get_by_id.return_value = None

    with pytest.raises(NotFoundError):

        await service.update_role(
            admin,
            999,
            UserRole.ADMIN,
        )

    uow.users.update.assert_not_awaited()


@pytest.mark.asyncio
async def test_regular_user_cannot_update_role(
    setup_service,
):

    service, uow = setup_service

    actor = User(id=1, role=UserRole.USER)

    with pytest.raises(ForbiddenError):

        await service.update_role(
            actor,
            1,
            UserRole.ADMIN,
        )

    uow.users.update.assert_not_awaited()
