from typing import Protocol

from src.models import Task, User, TaskPriority, TaskStatus

class DuplicateEmailError(Exception):
    """Email uniqueness constraint violation."""
    
class IUserRepository(Protocol):

    async def get_by_id(
        self, user_id: int
    ) -> User | None:
        ...

    async def get_by_email(
        self, email: str
    ) -> User | None:
        ...

    async def list_all(self) -> list[User]:
        ...

    async def create(self, user: User) -> User:
        ...

    async def update(self, user: User) -> User:
        ...


class ITaskRepository(Protocol):

    async def get_by_id(
        self,
        task_id: int,
        *,
        owner_id: int | None,
    ) -> Task | None:
        ...

    async def list_tasks(
        self,
        *,
        owner_id: int | None,
        offset: int = 0,
        limit: int = 20,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
    ) -> tuple[list[Task], int]:
        ...

    async def create(self, task: Task) -> Task:
        ...

    async def update(self, task: Task) -> Task:
        ...

    async def delete(self, task: Task) -> None:
        ...
