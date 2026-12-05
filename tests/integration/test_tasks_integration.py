import pytest
import pytest_asyncio

from sqlalchemy import text


USER_DATA = {
    "email": "tasks@example.com",
    "password": "SecurePassword123!",
    "name": "Task Integration User",
}


@pytest_asyncio.fixture
async def authenticated_user(client):

    response = await client.post(
        "/auth/register",
        json=USER_DATA,
    )

    assert response.status_code == 200, response.text

    user = response.json()

    response = await client.post(
        "/auth/login",
        json={
            "email": USER_DATA["email"],
            "password": USER_DATA["password"],
        },
    )

    assert response.status_code == 200, response.text

    token = response.json()["access_token"]

    headers = {
        "Authorization": f"Bearer {token}"
    }

    return user, headers


async def create_task(client, headers, **changes):

    data = {
        "title": "Integration Task",
        "description": "Integration test description",
        "status": "pending",
        "priority": "medium",
    }

    data.update(changes)

    response = await client.post(
        "/tasks",
        headers=headers,
        json=data,
    )

    assert response.status_code == 200, response.text

    return response.json()


@pytest.mark.asyncio
async def test_create_task(
    client,
    authenticated_user,
    test_engine,
    email_sender,
):

    user, headers = authenticated_user

    task = await create_task(
        client,
        headers,
        title="First integration task",
        priority="high",
    )

    assert task["id"] > 0
    assert task["user_id"] == user["id"]
    assert task["title"] == "First integration task"
    assert task["status"] == "pending"
    assert task["priority"] == "high"

    async with test_engine.connect() as connection:

        result = await connection.execute(
            text(
                "SELECT title, status, priority, user_id "
                "FROM tasks WHERE id = :task_id"
            ),
            {"task_id": task["id"]},
        )

        row = result.mappings().one()

    assert row["title"] == task["title"]
    assert row["status"] == "pending"
    assert row["priority"] == "high"
    assert row["user_id"] == user["id"]

    email_sender.assert_called_once_with(
        recipient=user["email"],
        task_id=task["id"],
        task_title=task["title"],
    )


@pytest.mark.asyncio
async def test_get_task(
    client,
    authenticated_user,
):

    _, headers = authenticated_user

    task = await create_task(client, headers)

    response = await client.get(
        f"/tasks/{task['id']}",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == task


@pytest.mark.asyncio
async def test_list_tasks(
    client,
    authenticated_user,
):

    _, headers = authenticated_user

    created = []

    for number in range(3):

        task = await create_task(
            client,
            headers,
            title=f"Task {number}",
        )

        created.append(task)

    response = await client.get(
        "/tasks",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 3
    assert data["page"] == 1
    assert data["page_size"] == 20

    actual_ids = [
        task["id"] for task in data["items"]
    ]

    expected_ids = [
        task["id"] for task in reversed(created)
    ]

    assert actual_ids == expected_ids


@pytest.mark.asyncio
async def test_pagination(
    client,
    authenticated_user,
):

    _, headers = authenticated_user

    created = []

    for number in range(5):

        task = await create_task(
            client,
            headers,
            title=f"Pagination task {number}",
        )

        created.append(task["id"])

    expected_ids = list(reversed(created))

    actual_ids = []

    for page, expected_count in [
        (1, 2),
        (2, 2),
        (3, 1),
        (4, 0),
    ]:

        response = await client.get(
            "/tasks",
            headers=headers,
            params={
                "page": page,
                "page_size": 2,
            },
        )

        assert response.status_code == 200

        data = response.json()

        assert data["total"] == 5
        assert data["page"] == page
        assert data["page_size"] == 2

        assert len(data["items"]) == expected_count

        actual_ids.extend(
            task["id"] for task in data["items"]
        )

    assert actual_ids == expected_ids


@pytest_asyncio.fixture
async def filter_tasks(
    client,
    authenticated_user,
):

    _, headers = authenticated_user

    tasks = []

    for status, priority in [
        ("pending", "high"),
        ("pending", "low"),
        ("in_progress", "high"),
        ("done", "medium"),
    ]:

        task = await create_task(
            client,
            headers,
            title=f"{status} - {priority}",
            status=status,
            priority=priority,
        )

        tasks.append(task)

    return tasks


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "filters, expected_indexes",
    [
        (
            {"status": "pending"},
            [0, 1],
        ),
        (
            {"priority": "high"},
            [0, 2],
        ),
        (
            {
                "status": "pending",
                "priority": "high",
            },
            [0],
        ),
    ],
)
async def test_task_filters(
    client,
    authenticated_user,
    filter_tasks,
    filters,
    expected_indexes,
):

    _, headers = authenticated_user

    response = await client.get(
        "/tasks",
        headers=headers,
        params=filters,
    )

    assert response.status_code == 200

    data = response.json()

    expected_ids = {
        filter_tasks[index]["id"]
        for index in expected_indexes
    }

    actual_ids = {
        task["id"]
        for task in data["items"]
    }

    assert data["total"] == len(expected_ids)
    assert len(data["items"]) == len(expected_ids)
    assert actual_ids == expected_ids


@pytest.mark.asyncio
async def test_partial_update(
    client,
    authenticated_user,
    test_engine,
):

    _, headers = authenticated_user

    original = await create_task(
        client,
        headers,
        title="Original title",
        description="Original description",
        priority="high",
    )

    task_id = original["id"]

    response = await client.put(
        f"/tasks/{task_id}",
        headers=headers,
        json={"status": "done"},
    )

    assert response.status_code == 200

    updated = response.json()

    assert updated["status"] == "done"

    for field in [
        "id",
        "title",
        "description",
        "priority",
        "deadline",
        "user_id",
        "created_at",
    ]:

        assert updated[field] == original[field]

    async with test_engine.connect() as connection:

        result = await connection.execute(
            text(
                "SELECT title, description, status, priority "
                "FROM tasks WHERE id = :task_id"
            ),
            {"task_id": task_id},
        )

        row = result.mappings().one()

    assert row["status"] == "done"
    assert row["title"] == "Original title"
    assert row["description"] == "Original description"
    assert row["priority"] == "high"


@pytest.mark.asyncio
async def test_clear_optional_fields(
    client,
    authenticated_user,
    test_engine,
):

    _, headers = authenticated_user

    task = await create_task(
        client,
        headers,
        description="Description to remove",
        deadline="2030-12-01T15:00:00+03:00",
    )

    task_id = task["id"]

    response = await client.put(
        f"/tasks/{task_id}",
        headers=headers,
        json={
            "description": None,
            "deadline": None,
        },
    )

    assert response.status_code == 200

    updated = response.json()

    assert updated["description"] is None
    assert updated["deadline"] is None

    async with test_engine.connect() as connection:

        result = await connection.execute(
            text(
                "SELECT description, deadline "
                "FROM tasks WHERE id = :task_id"
            ),
            {"task_id": task_id},
        )

        row = result.mappings().one()

    assert row["description"] is None
    assert row["deadline"] is None


@pytest.mark.asyncio
async def test_delete_task(
    client,
    authenticated_user,
    test_engine,
):

    _, headers = authenticated_user

    task = await create_task(client, headers)

    task_id = task["id"]

    response = await client.delete(
        f"/tasks/{task_id}",
        headers=headers,
    )

    assert response.status_code == 204
    assert response.content == b""

    response = await client.get(
        f"/tasks/{task_id}",
        headers=headers,
    )

    assert response.status_code == 404

    async with test_engine.connect() as connection:

        count = await connection.scalar(
            text(
                "SELECT count(*) FROM tasks "
                "WHERE id = :task_id"
            ),
            {"task_id": task_id},
        )

    assert count == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method",
    ["GET", "PUT", "DELETE"],
)
async def test_nonexistent_task(
    client,
    authenticated_user,
    method,
):

    _, headers = authenticated_user

    kwargs = {}

    if method == "PUT":

        kwargs["json"] = {
            "status": "done"
        }

    response = await client.request(
        method,
        "/tasks/999999",
        headers=headers,
        **kwargs,
    )

    assert response.status_code == 404

    assert response.json() == {
        "detail": "Task not found"
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {"title": "   "},
        {
            "title": "Unauthorized owner",
            "user_id": 999,
        },
    ],
)
async def test_invalid_task_creation(
    client,
    authenticated_user,
    test_engine,
    email_sender,
    payload,
):

    _, headers = authenticated_user

    response = await client.post(
        "/tasks",
        headers=headers,
        json=payload,
    )

    assert response.status_code == 422

    async with test_engine.connect() as connection:

        count = await connection.scalar(
            text("SELECT count(*) FROM tasks")
        )

    assert count == 0

    email_sender.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"status": "unknown"},
    ],
)
async def test_invalid_task_update(
    client,
    authenticated_user,
    payload,
):

    _, headers = authenticated_user

    original = await create_task(client, headers)

    task_id = original["id"]

    response = await client.put(
        f"/tasks/{task_id}",
        headers=headers,
        json=payload,
    )

    assert response.status_code == 422

    response = await client.get(
        f"/tasks/{task_id}",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == original
