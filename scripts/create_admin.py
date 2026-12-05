import asyncio
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from src.api.schemas.user import UserRegister
from src.core.database import engine
from src.core.security import hash_password
from src.interfaces.repositories import DuplicateEmailError
from src.models import User, UserRole
from src.utils.unit_of_work import UnitOfWork


async def create_admin(data: UserRegister) -> int:

    try:
        async with UnitOfWork() as uow:

            users = await uow.users.list_all()

            if any(
                user.role == UserRole.ADMIN
                for user in users
            ):
                print("ERROR: Administrator already exists")
                return 1

            existing_user = await uow.users.get_by_email(
                data.email
            )

            if existing_user is not None:
                print("ERROR: Email already registered")
                return 1

            hashed_password = await asyncio.to_thread(
                hash_password,
                data.password.get_secret_value(),
            )

            admin = User(
                email=data.email,
                name=data.name,
                hashed_password=hashed_password,
                role=UserRole.ADMIN,
            )

            admin = await uow.users.create(admin)

        print()
        print("SUCCESS: Administrator created")
        print("ID:", admin.id)
        print("Email:", admin.email)
        print("Name:", admin.name)
        print("Role:", admin.role.value)

        return 0

    except DuplicateEmailError:
        print("ERROR: Email already registered")
        return 1

    except SQLAlchemyError:
        print("ERROR: Database operation failed")
        return 1

    finally:
        await engine.dispose()


def main() -> int:

    print("Task Management System")
    print("Create first administrator")
    print()

    email = input("Email: ")
    name = input("Name: ")

    password = getpass("Password: ")
    confirmation = getpass("Confirm password: ")

    if password != confirmation:
        print("ERROR: Passwords do not match")
        return 1

    try:
        data = UserRegister(
            email=email,
            password=password,
            name=name,
        )

    except ValidationError as exc:

        print("ERROR: Invalid administrator data")

        for error in exc.errors():
            field = ".".join(
                str(item) for item in error["loc"]
            )
            print(f"  {field}: {error['msg']}")

        return 1

    return asyncio.run(create_admin(data))


if __name__ == "__main__":
    try:
        raise SystemExit(main())

    except (KeyboardInterrupt, EOFError):
        print("\nOperation cancelled")
        raise SystemExit(1)
