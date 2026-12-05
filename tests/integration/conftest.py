import os
import secrets
import subprocess
import sys

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
import pytest_asyncio

from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from testcontainers.community.postgres import PostgresContainer

from src import main
from src.api.dependencies import (
    get_user_service,
    get_task_service,
)
from src.api.routes import tasks as task_routes
from src.core import security
from src.services.user_service import UserService
from src.services.task_service import TaskService
from src.utils.unit_of_work import UnitOfWork


PROJECT_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def test_database_url():

    database_name = (
        "task_management_test_" + secrets.token_hex(4)
    )

    with PostgresContainer(
        image="postgres:15",
        username="test_user",
        password=secrets.token_hex(16),
        dbname=database_name,
        driver="asyncpg",
    ) as postgres:

        url = make_url(
            postgres.get_connection_url()
        )

        env = os.environ.copy()

        env.update({
            "POSTGRES_HOST": url.host,
            "POSTGRES_PORT": str(url.port),
            "POSTGRES_DB": url.database,
            "POSTGRES_USER": url.username,
            "POSTGRES_PASSWORD": url.password,
            "JWT_SECRET": secrets.token_hex(32),
        })

        subprocess.run(
            [
                sys.executable,
                "-m",
                "alembic",
                "upgrade",
                "head",
            ],
            cwd=PROJECT_ROOT,
            env=env,
            check=True,
        )

        yield url


@pytest_asyncio.fixture
async def test_engine(test_database_url):

    engine = create_async_engine(
        test_database_url,
        pool_pre_ping=True,
    )

    try:

        async with engine.begin() as connection:

            database = await connection.scalar(
                text("SELECT current_database()")
            )

            assert database == test_database_url.database

            assert database.startswith(
                "task_management_test_"
            )

            await connection.execute(
                text(
                    "TRUNCATE TABLE tasks, users "
                    "RESTART IDENTITY"
                )
            )

        yield engine

    finally:
        await engine.dispose()


@pytest.fixture
def test_session_factory(test_engine):

    return async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


@pytest.fixture
def email_sender(monkeypatch):

    sender = Mock()

    monkeypatch.setattr(
        task_routes,
        "send_task_created_email",
        sender,
    )

    return sender


@pytest_asyncio.fixture
async def client(
    test_engine,
    test_session_factory,
    email_sender,
    monkeypatch,
):

    def uow_factory():
        return UnitOfWork(
            session_factory=test_session_factory
        )

    monkeypatch.setitem(
        main.app.dependency_overrides,
        get_user_service,
        lambda: UserService(uow_factory),
    )

    monkeypatch.setitem(
        main.app.dependency_overrides,
        get_task_service,
        lambda: TaskService(uow_factory),
    )

    monkeypatch.setattr(
        main,
        "engine",
        test_engine,
    )

    test_security_settings = SimpleNamespace(
        jwt_secret=SecretStr(secrets.token_hex(32)),
        jwt_algorithm="HS256",
        jwt_expire_minutes=30,
    )

    monkeypatch.setattr(
        security,
        "get_settings",
        lambda: test_security_settings,
    )

    async with main.app.router.lifespan_context(main.app):

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=main.app),
            base_url="http://test",
        ) as http_client:

            yield http_client
