from types import TracebackType
from typing import Protocol, Self

from src.interfaces.repositories import (
    IUserRepository,
    ITaskRepository,
)


class IUnitOfWork(Protocol):

    users: IUserRepository
    tasks: ITaskRepository

    async def __aenter__(self) -> Self:
        ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        ...
