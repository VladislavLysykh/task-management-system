from datetime import datetime, timezone
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
import pytest_asyncio

from src.main import app
from src.api.dependencies import (
    get_current_user,
    get_task_service,
)
from src.api.routes import tasks as task_routes
from src.core.exceptions import (
    NotFoundError,
    ValidationError,
)
from src.models import (
    User,
    UserRole,
    Task,
    TaskStatus,
    TaskPriority,
)
from src.services.task_service import TaskService


@pytest.fixture
def actor():
    return User(
        id=1,
        email="user@example.com",
        role=UserRole.USER,
    )


@pytest.fixture
def example_task():
    now = datetime.now(timezone.utc)

    return Task(
        id=101,
        title="Test Task",
        description=None,
        status=TaskStatus.PENDING,
        priority=TaskPriority.MEDIUM,
        deadline=None,
        user_id=1,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def mock_service(monkeypatch, actor, example_task):

    service = Mock(spec=TaskService)

    service.create = AsyncMock(
        return_value=example_task,
    )

    service.get_by_id = AsyncMock(
        return_value=example_task,
    )

    service.list_tasks = AsyncMock(
        return_value=([example_task], 11),
    )

    service.update = AsyncMock(
        return_value=example_task,
    )

    service.delete = AsyncMock(
        return_value=None,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: actor,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_task_service,
        lambda: service,
    )

    return service


@pytest.fixture(autouse=True)
def mock_email_notification(monkeypatch):

    sender = Mock()

    monkeypatch.setattr(
        task_routes,
        "send_task_created_email",
        sender,
    )

    return sender


@pytest_asyncio.fixture
async def client(mock_service):

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        yield client


@pytest.mark.asyncio
async def test_create_task(
    client,
    mock_service,
    actor,
    mock_email_notification,
):

    response = await client.post(
        "/tasks",
        json={"title": "Test Task"},
    )

    assert response.status_code == 200
    assert response.json()["id"] == 101
    assert response.json()["user_id"] == 1

    mock_service.create.assert_awaited_once_with(
        actor,
        title="Test Task",
        description=None,
        status=TaskStatus.PENDING,
        priority=TaskPriority.MEDIUM,
        deadline=None,
    )

    mock_email_notification.assert_called_once_with(
        recipient="user@example.com",
        task_id=101,
        task_title="Test Task",
    )


@pytest.mark.asyncio
async def test_list_tasks(
    client,
    mock_service,
    actor,
):

    response = await client.get(
        "/tasks",
        params={
            "page": 2,
            "page_size": 10,
            "status": "pending",
            "priority": "medium",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 11
    assert data["page"] == 2
    assert data["page_size"] == 10
    assert len(data["items"]) == 1

    mock_service.list_tasks.assert_awaited_once_with(
        actor,
        page=2,
        page_size=10,
        status=TaskStatus.PENDING,
        priority=TaskPriority.MEDIUM,
    )


@pytest.mark.asyncio
async def test_get_task(
    client,
    mock_service,
    actor,
):

    response = await client.get("/tasks/101")

    assert response.status_code == 200
    assert response.json()["id"] == 101

    mock_service.get_by_id.assert_awaited_once_with(
        actor,
        101,
    )


@pytest.mark.asyncio
async def test_update_task(
    client,
    mock_service,
    actor,
    example_task,
):

    example_task.status = TaskStatus.DONE

    response = await client.put(
        "/tasks/101",
        json={"status": "done"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "done"

    mock_service.update.assert_awaited_once_with(
        actor,
        101,
        {"status": TaskStatus.DONE},
    )


@pytest.mark.asyncio
async def test_delete_task(
    client,
    mock_service,
    actor,
):

    response = await client.delete("/tasks/101")

    assert response.status_code == 204
    assert response.content == b""

    mock_service.delete.assert_awaited_once_with(
        actor,
        101,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method, service_method",
    [
        ("GET", "get_by_id"),
        ("PUT", "update"),
        ("DELETE", "delete"),
    ],
)
async def test_task_not_found(
    client,
    mock_service,
    method,
    service_method,
):

    getattr(
        mock_service,
        service_method,
    ).side_effect = NotFoundError(
        "Task not found"
    )

    kwargs = {}

    if method == "PUT":
        kwargs["json"] = {"status": "done"}

    response = await client.request(
        method,
        "/tasks/999",
        **kwargs,
    )

    assert response.status_code == 404

    assert response.json() == {
        "detail": "Task not found",
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method, path, payload",
    [
        (
            "POST",
            "/tasks",
            {"title": "Test Task", "user_id": 2},
        ),
        ("PUT", "/tasks/101", {}),
        ("PUT", "/tasks/101", {"title": None}),
    ],
)
async def test_invalid_task_data(
    client,
    mock_service,
    method,
    path,
    payload,
):

    response = await client.request(
        method,
        path,
        json=payload,
    )

    assert response.status_code == 422

    mock_service.create.assert_not_awaited()
    mock_service.update.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"page_size": 101},
    ],
)
async def test_invalid_pagination(
    client,
    mock_service,
    params,
):

    response = await client.get(
        "/tasks",
        params=params,
    )

    assert response.status_code == 422

    mock_service.list_tasks.assert_not_awaited()


@pytest.mark.asyncio
async def test_tasks_require_authentication(
    client,
    mock_service,
    monkeypatch,
):

    monkeypatch.delitem(
        app.dependency_overrides,
        get_current_user,
    )

    response = await client.get("/tasks")

    assert response.status_code == 401

    assert response.headers[
        "WWW-Authenticate"
    ] == "Bearer"

    mock_service.list_tasks.assert_not_awaited()


@pytest.mark.asyncio
async def test_failed_creation_does_not_send_email(
    client,
    mock_service,
    mock_email_notification,
):

    mock_service.create.side_effect = ValidationError(
        "Task creation failed"
    )

    response = await client.post(
        "/tasks",
        json={"title": "Test Task"},
    )

    assert response.status_code == 422

    mock_email_notification.assert_not_called()
