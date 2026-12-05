from typing import Annotated

from fastapi import Depends
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials,
)

from src.core.exceptions import (
    AuthenticationError,
    ForbiddenError,
)
from src.core.security import (
    decode_access_token,
    InvalidAccessTokenError,
)
from src.models import User, UserRole
from src.services.user_service import UserService
from src.utils.unit_of_work import UnitOfWork
from src.services.task_service import TaskService

bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="BearerAuth",
    bearerFormat="JWT",
)


def get_user_service() -> UserService:

    return UserService(
        uow_factory=UnitOfWork,
    )


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    user_service: Annotated[
        UserService,
        Depends(get_user_service),
    ],
) -> User:

    if credentials is None:
        raise AuthenticationError(
            "Authentication required"
        )

    try:
        user_id = decode_access_token(
            credentials.credentials
        )

    except InvalidAccessTokenError as exc:
        raise AuthenticationError(
            "Invalid or expired access token"
        ) from exc

    return await user_service.get_user_by_id(
        user_id
    )


async def require_admin(
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
) -> User:

    if current_user.role != UserRole.ADMIN:
        raise ForbiddenError(
            "Administrator privileges required"
        )

    return current_user


UserServiceDep = Annotated[
    UserService,
    Depends(get_user_service),
]

CurrentUserDep = Annotated[
    User,
    Depends(get_current_user),
]

AdminUserDep = Annotated[
    User,
    Depends(require_admin),
]

def get_task_service() -> TaskService:

    return TaskService(
        uow_factory=UnitOfWork,
    )


TaskServiceDep = Annotated[
    TaskService,
    Depends(get_task_service),
]
