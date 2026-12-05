from unittest.mock import AsyncMock, MagicMock

import pytest

from src.core.exceptions import (
    ForbiddenError,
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
def setup_service():

    uow = MagicMock()

    uow.__aenter__.return_value = uow
    uow.__aexit__.return_value = False

    uow.tasks = AsyncMock()

    service = TaskService(lambda: uow)

    return service, uow


@pytest.fixture
def example_task():

    return Task(
        id=101,
        title="Test Task",
        description="Test description",
        status=TaskStatus.PENDING,
        priority=TaskPriority.MEDIUM,
        user_id=1,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role",
    [UserRole.USER, UserRole.ADMIN],
)
async def test_create_task(setup_service, role):

    service, uow = setup_service

    actor = User(id=1, role=role)

    async def create(task):
        task.id = 101
        return task

    uow.tasks.create.side_effect = create

    task = await service.create(
        actor,
        title="New Task",
    )

    assert task.id == 101
    assert task.title == "New Task"
    assert task.user_id == actor.id
    assert task.status == TaskStatus.PENDING
    assert task.priority == TaskPriority.MEDIUM

    uow.tasks.create.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role, expected_owner",
    [
        (UserRole.USER, 1),
        (UserRole.ADMIN, None),
    ],
)
async def test_list_tasks(
    setup_service,
    example_task,
    role,
    expected_owner,
):

    service, uow = setup_service

    actor = User(id=1, role=role)

    uow.tasks.list_tasks.return_value = (
        [example_task],
        25,
    )

    tasks, total = await service.list_tasks(
        actor,
        page=2,
        page_size=10,
        status=TaskStatus.PENDING,
        priority=TaskPriority.HIGH,
    )

    assert len(tasks) == 1
    assert total == 25

    uow.tasks.list_tasks.assert_awaited_once_with(
        owner_id=expected_owner,
        offset=10,
        limit=10,
        status=TaskStatus.PENDING,
        priority=TaskPriority.HIGH,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role, expected_owner",
    [
        (UserRole.USER, 1),
        (UserRole.ADMIN, None),
    ],
)
async def test_get_task(
    setup_service,
    example_task,
    role,
    expected_owner,
):

    service, uow = setup_service

    actor = User(id=1, role=role)

    uow.tasks.get_by_id.return_value = example_task

    task = await service.get_by_id(actor, 101)

    assert task.id == 101

    uow.tasks.get_by_id.assert_awaited_once_with(
        101,
        owner_id=expected_owner,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "operation",
    ["get", "update", "delete"],
)
async def test_inaccessible_task(
    setup_service,
    operation,
):

    service, uow = setup_service

    actor = User(id=2, role=UserRole.USER)

    uow.tasks.get_by_id.return_value = None

    with pytest.raises(
        NotFoundError,
        match="Task not found",
    ):

        if operation == "get":

            await service.get_by_id(actor, 101)

        elif operation == "update":

            await service.update(
                actor,
                101,
                {"status": TaskStatus.DONE},
            )

        else:

            await service.delete(actor, 101)

    uow.tasks.get_by_id.assert_awaited_once_with(
        101,
        owner_id=2,
    )

    uow.tasks.update.assert_not_awaited()
    uow.tasks.delete.assert_not_awaited()


@pytest.mark.asyncio
async def test_partial_update(
    setup_service,
    example_task,
):

    service, uow = setup_service

    actor = User(id=1, role=UserRole.USER)

    uow.tasks.get_by_id.return_value = example_task
    uow.tasks.update.return_value = example_task

    task = await service.update(
        actor,
        101,
        {
            "status": TaskStatus.DONE,
            "description": None,
        },
    )

    assert task.status == TaskStatus.DONE
    assert task.description is None
    assert task.title == "Test Task"
    assert task.user_id == 1

    uow.tasks.update.assert_awaited_once_with(
        example_task
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"user_id": 2},
        {"title": None},
        {"status": None},
        {"priority": None},
    ],
)
async def test_invalid_update(
    setup_service,
    changes,
):

    service, uow = setup_service

    actor = User(id=1, role=UserRole.USER)

    with pytest.raises(ValidationError):

        await service.update(
            actor,
            101,
            changes,
        )

    uow.tasks.get_by_id.assert_not_awaited()
    uow.tasks.update.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_task(
    setup_service,
    example_task,
):

    service, uow = setup_service

    actor = User(id=1, role=UserRole.USER)

    uow.tasks.get_by_id.return_value = example_task

    await service.delete(actor, 101)

    uow.tasks.get_by_id.assert_awaited_once_with(
        101,
        owner_id=1,
    )

    uow.tasks.delete.assert_awaited_once_with(
        example_task
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "page, page_size",
    [
        (0, 20),
        (1, 0),
        (1, 101),
    ],
)
async def test_invalid_pagination(
    setup_service,
    page,
    page_size,
):

    service, uow = setup_service

    actor = User(id=1, role=UserRole.USER)

    with pytest.raises(ValidationError):

        await service.list_tasks(
            actor,
            page=page,
            page_size=page_size,
        )

    uow.tasks.list_tasks.assert_not_awaited()


@pytest.mark.asyncio
async def test_unknown_role(setup_service):

    service, uow = setup_service

    actor = User(id=1, role="UNKNOWN")

    with pytest.raises(ForbiddenError):

        await service.list_tasks(actor)

    uow.tasks.list_tasks.assert_not_awaited()
