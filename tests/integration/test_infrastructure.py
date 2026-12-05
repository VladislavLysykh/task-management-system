import pytest

from sqlalchemy import text


@pytest.mark.asyncio
async def test_database_migrations(
    test_engine,
    test_database_url,
):

    async with test_engine.connect() as connection:

        database = await connection.scalar(
            text("SELECT current_database()")
        )

        assert database == test_database_url.database

        assert database.startswith(
            "task_management_test_"
        )

        result = await connection.execute(
            text(
                "SELECT table_name "
                "FROM information_schema.tables "
                "WHERE table_schema = 'public'"
            )
        )

        tables = set(result.scalars().all())

        assert {
            "users",
            "tasks",
            "alembic_version",
        }.issubset(tables)

        revision = await connection.scalar(
            text(
                "SELECT version_num "
                "FROM alembic_version"
            )
        )

        assert revision is not None

        print("\nDatabase:", database)
        print("Tables:", sorted(tables))
        print("Migration:", revision)


@pytest.mark.asyncio
async def test_application_health(client):

    response = await client.get("/health")

    assert response.status_code == 200

    assert response.json() == {
        "status": "ok",
        "database": "connected",
    }
