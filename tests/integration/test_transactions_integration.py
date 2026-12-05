import asyncio

import pytest

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from src.core.security import hash_password
from src.interfaces.repositories import DuplicateEmailError
from src.models import User, UserRole, Task
from src.repositories.user_repo import UserRepository
from src.utils.unit_of_work import UnitOfWork


PASSWORD = "SecurePassword123!"


def build_user(email, hashed_password):

    return User(
        email=email,
        name="Transaction Test User",
        hashed_password=hashed_password,
        role=UserRole.USER,
    )


async def count_records(test_engine):

    async with test_engine.connect() as connection:

        users = await connection.scalar(
            text("SELECT count(*) FROM users")
        )

        tasks = await connection.scalar(
            text("SELECT count(*) FROM tasks")
        )

    return users, tasks


# 1. Successful transaction


@pytest.mark.asyncio
async def test_successful_transaction_commit(
    test_engine,
    test_session_factory,
):

    hashed_password = await asyncio.to_thread(
        hash_password,
        PASSWORD,
    )

    async with UnitOfWork(
        session_factory=test_session_factory
    ) as uow:

        user = await uow.users.create(
            build_user(
                "commit@example.com",
                hashed_password,
            )
        )

        task = await uow.tasks.create(
            Task(
                title="Committed task",
                user_id=user.id,
            )
        )

        user_id = user.id
        task_id = task.id

    # Check data using a separate connection.

    assert await count_records(test_engine) == (1, 1)

    async with test_engine.connect() as connection:

        owner_id = await connection.scalar(
            text(
                "SELECT user_id FROM tasks "
                "WHERE id = :task_id"
            ),
            {"task_id": task_id},
        )

    assert owner_id == user_id


# 2. Explicit exception and rollback


@pytest.mark.asyncio
async def test_transaction_rollback(
    test_engine,
    test_session_factory,
):

    hashed_password = await asyncio.to_thread(
        hash_password,
        PASSWORD,
    )

    with pytest.raises(
        RuntimeError,
        match="Forced transaction failure",
    ):

        async with UnitOfWork(
            session_factory=test_session_factory
        ) as uow:

            user = await uow.users.create(
                build_user(
                    "rollback@example.com",
                    hashed_password,
                )
            )

            await uow.tasks.create(
                Task(
                    title="Task to roll back",
                    user_id=user.id,
                )
            )

            raise RuntimeError(
                "Forced transaction failure"
            )

    assert await count_records(test_engine) == (0, 0)


# 3. UNIQUE constraint violation


@pytest.mark.asyncio
async def test_duplicate_email_rolls_back_transaction(
    test_engine,
    test_session_factory,
):

    hashed_password = await asyncio.to_thread(
        hash_password,
        PASSWORD,
    )

    with pytest.raises(DuplicateEmailError):

        async with UnitOfWork(
            session_factory=test_session_factory
        ) as uow:

            await uow.users.create(
                build_user(
                    "duplicate@example.com",
                    hashed_password,
                )
            )

            await uow.users.create(
                build_user(
                    "duplicate@example.com",
                    hashed_password,
                )
            )

    # Both inserts must be rolled back.

    assert await count_records(test_engine) == (0, 0)


# 4. Concurrent registration with identical emails


@pytest.mark.asyncio
async def test_concurrent_duplicate_registration(
    client,
    test_engine,
    monkeypatch,
):

    target_email = "race@example.com"

    barrier = asyncio.Barrier(2)

    original_get_by_email = (
        UserRepository.get_by_email
    )

    async def synchronized_get_by_email(
        self,
        email,
    ):

        user = await original_get_by_email(
            self,
            email,
        )

        if email == target_email and user is None:

            await barrier.wait()

        return user

    monkeypatch.setattr(
        UserRepository,
        "get_by_email",
        synchronized_get_by_email,
    )

    payload = {
        "email": target_email,
        "password": PASSWORD,
        "name": "Concurrent User",
    }

    responses = await asyncio.wait_for(
        asyncio.gather(
            client.post(
                "/auth/register",
                json=payload,
            ),
            client.post(
                "/auth/register",
                json=payload,
            ),
        ),
        timeout=30,
    )

    codes = sorted(
        response.status_code
        for response in responses
    )

    assert codes == [200, 409]

    conflict_response = next(
        response
        for response in responses
        if response.status_code == 409
    )

    assert conflict_response.json() == {
        "detail": "Email already registered"
    }

    assert await count_records(test_engine) == (1, 0)


# 5. Concurrent registration with different emails


@pytest.mark.asyncio
async def test_concurrent_unique_registrations(
    client,
    test_engine,
):

    responses = await asyncio.gather(
        *[
            client.post(
                "/auth/register",
                json={
                    "email": f"user{number}@example.com",
                    "password": PASSWORD,
                    "name": f"Concurrent User {number}",
                },
            )
            for number in range(2)
        ]
    )

    assert all(
        response.status_code == 200
        for response in responses
    )

    user_ids = {
        response.json()["id"]
        for response in responses
    }

    assert len(user_ids) == 2

    assert await count_records(test_engine) == (2, 0)


# 6. Concurrent task creation


@pytest.mark.asyncio
async def test_concurrent_task_creation(
    client,
    test_engine,
    email_sender,
):

    credentials = {
        "email": "tasks-race@example.com",
        "password": PASSWORD,
    }

    response = await client.post(
        "/auth/register",
        json={
            **credentials,
            "name": "Concurrent Task Owner",
        },
    )

    assert response.status_code == 200

    user_id = response.json()["id"]

    response = await client.post(
        "/auth/login",
        json=credentials,
    )

    assert response.status_code == 200

    token = response.json()["access_token"]

    headers = {
        "Authorization": f"Bearer {token}",
    }

    task_count = 5

    responses = await asyncio.gather(
        *[
            client.post(
                "/tasks",
                headers=headers,
                json={
                    "title": f"Concurrent task {number}",
                },
            )
            for number in range(task_count)
        ]
    )

    assert all(
        response.status_code == 200
        for response in responses
    )

    tasks = [
        response.json()
        for response in responses
    ]

    task_ids = {
        task["id"]
        for task in tasks
    }

    assert len(task_ids) == task_count

    assert all(
        task["user_id"] == user_id
        for task in tasks
    )

    assert await count_records(test_engine) == (
        1,
        task_count,
    )

    assert email_sender.call_count == task_count

    response = await client.get(
        "/tasks",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == task_count

    assert {
        task["id"]
        for task in data["items"]
    } == task_ids


# 7. Foreign key constraint violation


@pytest.mark.asyncio
async def test_foreign_key_violation_rollback(
    test_engine,
    test_session_factory,
):

    hashed_password = await asyncio.to_thread(
        hash_password,
        PASSWORD,
    )

    with pytest.raises(IntegrityError) as error:

        async with UnitOfWork(
            session_factory=test_session_factory
        ) as uow:

            await uow.users.create(
                build_user(
                    "foreign-key@example.com",
                    hashed_password,
                )
            )

            await uow.tasks.create(
                Task(
                    title="Task with invalid owner",
                    user_id=999999,
                )
            )

    # PostgreSQL SQLSTATE 23503:
    # foreign_key_violation.

    assert error.value.orig.sqlstate == "23503"

    assert await count_records(test_engine) == (0, 0)
