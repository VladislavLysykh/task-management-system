from datetime import datetime, timezone

import pytest

from pydantic import ValidationError

from src.api.schemas.task import (
    TaskCreate,
    TaskUpdate,
    TaskResponse,
    TaskListResponse,
)

from src.models import (
    Task,
    TaskStatus,
    TaskPriority,
)


def test_create_defaults():

    task = TaskCreate(title="Test Task")

    assert task.title == "Test Task"
    assert task.status == TaskStatus.PENDING
    assert task.priority == TaskPriority.MEDIUM
    assert task.description is None
    assert task.deadline is None


def test_title_normalization():

    task = TaskCreate(
        title="  Test Task  ",
    )

    assert task.title == "Test Task"


@pytest.mark.parametrize(
    "field, value",
    [
        ("title", "   "),
        ("title", "a" * 256),
        ("description", "a" * 10001),
        ("status", "unknown"),
        ("priority", "critical"),
        ("user_id", 100),
        ("deadline", "invalid-date"),
        ("title", None),
    ],
)
def test_invalid_task_creation(field, value):

    data = {"title": "Test Task"}

    data[field] = value

    with pytest.raises(ValidationError):
        TaskCreate(**data)


@pytest.mark.parametrize(
    "deadline, expected_hour",
    [
        ("2026-12-01T15:00:00+03:00", 12),
        ("2026-12-01T15:00:00Z", 15),
        ("2026-12-01T15:00:00", 15),
    ],
)
def test_deadline_normalization(
    deadline,
    expected_hour,
):

    task = TaskCreate(
        title="Test Task",
        deadline=deadline,
    )

    assert task.deadline.tzinfo == timezone.utc
    assert task.deadline.hour == expected_hour


def test_partial_update():

    task = TaskUpdate(
        status=TaskStatus.DONE,
    )

    assert task.model_dump(
        exclude_unset=True
    ) == {
        "status": TaskStatus.DONE,
    }


def test_clear_optional_fields():

    task = TaskUpdate(
        description=None,
        deadline=None,
    )

    assert task.model_dump(
        exclude_unset=True
    ) == {
        "description": None,
        "deadline": None,
    }


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"title": None},
        {"status": None},
        {"priority": None},
        {"user_id": 2},
        {"title": "   "},
    ],
)
def test_invalid_task_update(data):

    with pytest.raises(ValidationError):
        TaskUpdate(**data)


@pytest.fixture
def example_task():

    now = datetime.now(timezone.utc)

    return Task(
        id=1,
        title="Test Task",
        description="Test description",
        status=TaskStatus.PENDING,
        priority=TaskPriority.HIGH,
        deadline=None,
        user_id=1,
        created_at=now,
        updated_at=now,
    )


def test_task_response(example_task):

    response = TaskResponse.model_validate(
        example_task
    )

    data = response.model_dump(mode="json")

    assert data["id"] == 1
    assert data["title"] == "Test Task"
    assert data["user_id"] == 1
    assert data["status"] == "pending"
    assert data["priority"] == "high"


def test_task_list_response(example_task):

    task = TaskResponse.model_validate(
        example_task
    )

    response = TaskListResponse(
        items=[task],
        total=1,
        page=1,
        page_size=20,
    )

    assert len(response.items) == 1
    assert response.total == 1
    assert response.page == 1
    assert response.page_size == 20
