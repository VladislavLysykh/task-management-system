from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import User

from sqlalchemy.exc import IntegrityError
from src.interfaces.repositories import DuplicateEmailError

class UserRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(
        self, user_id: int
    ) -> User | None:

        return await self.session.get(User, user_id)

    async def get_by_email(
        self, email: str
    ) -> User | None:

        query = select(User).where(User.email == email)

        result = await self.session.execute(query)

        return result.scalar_one_or_none()

    async def list_all(self) -> list[User]:

        query = select(User).order_by(User.id)

        result = await self.session.scalars(query)

        return list(result.all())

    async def create(self, user: User) -> User:

        self.session.add(user)

        try:
            await self.session.flush()

        except IntegrityError as exc:

            original = exc.orig
            cause = getattr(original, "__cause__", None)

            sqlstate = getattr(original, "sqlstate", None)

            constraint_name = (
                getattr(original, "constraint_name", None)
                or getattr(cause, "constraint_name", None)
            )

            if (
                sqlstate == "23505"
                and constraint_name == "users_email_key"
            ):
                raise DuplicateEmailError() from exc

            raise

        await self.session.refresh(user)

        return user


    async def update(self, user: User) -> User:

        await self.session.flush()
        await self.session.refresh(user)

        return user
