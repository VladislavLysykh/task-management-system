import asyncio
import os
import secrets
import subprocess
import sys

from pathlib import Path

import pytest

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def run_migration(database_url, *arguments):

    assert database_url.database.startswith(
        "task_management_test_"
    )

    env = os.environ.copy()

    env.update({
        "POSTGRES_HOST": database_url.host,
        "POSTGRES_PORT": str(database_url.port),
        "POSTGRES_DB": database_url.database,
        "POSTGRES_USER": database_url.username,
        "POSTGRES_PASSWORD": database_url.password,
        "JWT_SECRET": secrets.token_hex(32),
    })

    subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            *arguments,
        ],
        cwd=PROJECT_ROOT,
        env=env,
        check=True,
        timeout=90,
    )


async def get_tables(engine):

    async with engine.connect() as connection:

        result = await connection.execute(
            text(
                "SELECT table_name "
                "FROM information_schema.tables "
                "WHERE table_schema = 'public'"
            )
        )

        return set(result.scalars().all())


async def get_enum_types(engine):

    async with engine.connect() as connection:

        result = await connection.execute(
            text(
                "SELECT t.typname "
                "FROM pg_type t "
                "JOIN pg_namespace n "
                "ON n.oid = t.typnamespace "
                "WHERE t.typtype = 'e' "
                "AND n.nspname = 'public'"
            )
        )

        return set(result.scalars().all())


async def get_revision(engine):

    async with engine.connect() as connection:

        return await connection.scalar(
            text(
                "SELECT version_num "
                "FROM alembic_version"
            )
        )


@pytest.mark.asyncio
async def test_migration_downgrade_and_upgrade(
    test_database_url,
):

    engine = create_async_engine(
        test_database_url,
        poolclass=NullPool,
    )

    expected_tables = {
        "users",
        "tasks",
        "alembic_version",
    }

    expected_types = {
        "user_role",
        "task_status",
        "task_priority",
    }

    try:

        # Safety check.

        async with engine.connect() as connection:

            database = await connection.scalar(
                text("SELECT current_database()")
            )

        assert database == test_database_url.database

        assert database.startswith(
            "task_management_test_"
        )

        # Check the original schema.

        original_tables = await get_tables(engine)
        original_types = await get_enum_types(engine)
        original_revision = await get_revision(engine)

        assert expected_tables.issubset(
            original_tables
        )

        assert expected_types.issubset(
            original_types
        )

        assert original_revision is not None

        try:

            # Remove migrations.

            await asyncio.to_thread(
                run_migration,
                test_database_url,
                "downgrade",
                "base",
            )

            tables = await get_tables(engine)
            enum_types = await get_enum_types(engine)

            assert "users" not in tables
            assert "tasks" not in tables

            assert expected_types.isdisjoint(
                enum_types
            )

        finally:

            # Restore migrations even if assertions fail.

            await asyncio.to_thread(
                run_migration,
                test_database_url,
                "upgrade",
                "head",
            )

        restored_tables = await get_tables(engine)
        restored_types = await get_enum_types(engine)
        restored_revision = await get_revision(engine)

        assert restored_tables == original_tables
        assert restored_types == original_types

        assert restored_revision == original_revision

    finally:

        await engine.dispose()
