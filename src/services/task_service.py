from collections.abc import Callable
from datetime import datetime

from src.core.exceptions import (
    ForbiddenError,
    NotFoundError,
    ValidationError,
)
from src.interfaces.unit_of_work import IUnitOfWork
from src.models import (
    User,
    UserRole,
    Task,
    TaskStatus,
    TaskPriority,
)


class TaskService:

    UPDATABLE_FIELDS = frozenset({
        "title",
        "description",
        "status",
        "priority",
        "deadline",
    })

    def __init__(
        self,
        uow_factory: Callable[[], IUnitOfWork],
    ):
        self.uow_factory = uow_factory

    @staticmethod
    def _owner_scope(actor: User) -> int | None:

        if not isinstance(actor.id, int) or actor.id <= 0:
            raise ForbiddenError("Invalid user")

        if actor.role == UserRole.ADMIN:
            return None

        if actor.role == UserRole.USER:
            return actor.id

        raise ForbiddenError("Unsupported user role")

    async def create(
        self,
        actor: User,
        *,
        title: str,
        description: str | None = None,
        status: TaskStatus = TaskStatus.PENDING,
        priority: TaskPriority = TaskPriority.MEDIUM,
        deadline: datetime | None = None,
    ) -> Task:

        self._owner_scope(actor)

        async with self.uow_factory() as uow:

            task = Task(
                title=title,
                description=description,
                status=status,
                priority=priority,
                deadline=deadline,
                user_id=actor.id,
            )

            task = await uow.tasks.create(task)

        return task

    async def get_by_id(
        self,
        actor: User,
        task_id: int,
    ) -> Task:

        owner_id = self._owner_scope(actor)

        async with self.uow_factory() as uow:

            task = await uow.tasks.get_by_id(
                task_id,
                owner_id=owner_id,
            )

            if task is None:
                raise NotFoundError("Task not found")

        return task

    async def list_tasks(
        self,
        actor: User,
        *,
        page: int = 1,
        page_size: int = 20,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
    ) -> tuple[list[Task], int]:

        owner_id = self._owner_scope(actor)

        if page < 1 or not 1 <= page_size <= 100:
            raise ValidationError(
                "Invalid pagination parameters"
            )

        offset = (page - 1) * page_size

        if offset > 9223372036854775807:
            raise ValidationError("Page number is too large")

        async with self.uow_factory() as uow:

            tasks, total = await uow.tasks.list_tasks(
                owner_id=owner_id,
                offset=offset,
                limit=page_size,
                status=status,
                priority=priority,
            )

        return tasks, total

    async def update(
        self,
        actor: User,
        task_id: int,
        changes: dict[str, object],
    ) -> Task:

        owner_id = self._owner_scope(actor)

        if not changes:
            raise ValidationError(
                "At least one field must be provided"
            )

        if changes.keys() - self.UPDATABLE_FIELDS:
            raise ValidationError(
                "One or more fields cannot be updated"
            )

        for field in ("title", "status", "priority"):

            if field in changes and changes[field] is None:
                raise ValidationError(
                    f"{field} cannot be null"
                )

        async with self.uow_factory() as uow:

            task = await uow.tasks.get_by_id(
                task_id,
                owner_id=owner_id,
            )

            if task is None:
                raise NotFoundError("Task not found")

            for field, value in changes.items():
                setattr(task, field, value)

            task = await uow.tasks.update(task)

        return task

    async def delete(
        self,
        actor: User,
        task_id: int,
    ) -> None:

        owner_id = self._owner_scope(actor)

        async with self.uow_factory() as uow:

            task = await uow.tasks.get_by_id(
                task_id,
                owner_id=owner_id,
            )

            if task is None:
                raise NotFoundError("Task not found")

            await uow.tasks.delete(task)
