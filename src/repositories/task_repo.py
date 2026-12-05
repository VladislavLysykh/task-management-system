from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Task, TaskPriority, TaskStatus


class TaskRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(
        self,
        task_id: int,
        *,
        owner_id: int | None,
    ) -> Task | None:

        query = select(Task).where(Task.id == task_id)

        if owner_id is not None:
            query = query.where(
                Task.user_id == owner_id
            )

        result = await self.session.execute(query)

        return result.scalar_one_or_none()

    async def list_tasks(
        self,
        *,
        owner_id: int | None,
        offset: int = 0,
        limit: int = 20,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
    ) -> tuple[list[Task], int]:

        conditions = []

        if owner_id is not None:
            conditions.append(Task.user_id == owner_id)

        if status is not None:
            conditions.append(Task.status == status)

        if priority is not None:
            conditions.append(Task.priority == priority)

        count_query = (
            select(func.count())
            .select_from(Task)
            .where(*conditions)
        )

        total = await self.session.scalar(count_query)

        query = (
            select(Task)
            .where(*conditions)
            .order_by(
                Task.created_at.desc(),
                Task.id.desc(),
            )
            .offset(offset)
            .limit(limit)
        )

        result = await self.session.scalars(query)

        return list(result.all()), int(total or 0)

    async def create(self, task: Task) -> Task:

        self.session.add(task)

        await self.session.flush()
        await self.session.refresh(task)

        return task

    async def update(self, task: Task) -> Task:

        await self.session.flush()
        await self.session.refresh(task)

        return task

    async def delete(self, task: Task) -> None:

        await self.session.delete(task)
        await self.session.flush()
