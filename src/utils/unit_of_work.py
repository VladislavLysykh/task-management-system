from types import TracebackType

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
)

from src.core.database import async_session_factory
from src.interfaces.repositories import (
    IUserRepository,
    ITaskRepository,
)
from src.repositories.user_repo import UserRepository
from src.repositories.task_repo import TaskRepository


class UnitOfWork:

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession]
        = async_session_factory,
    ):

        self.session_factory = session_factory

        self.session: AsyncSession
        self.users: IUserRepository
        self.tasks: ITaskRepository

    async def __aenter__(self):

        self.session = self.session_factory()

        self.users = UserRepository(self.session)
        self.tasks = TaskRepository(self.session)

        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:

        try:
            if exc_type is not None:
                await self.session.rollback()

            else:
                try:
                    await self.session.commit()

                except BaseException:
                    await self.session.rollback()
                    raise

        finally:
            await self.session.close()
