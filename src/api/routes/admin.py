from typing import Annotated

from fastapi import APIRouter, Path

from src.api.dependencies import (
    AdminUserDep,
    UserServiceDep,
)
from src.api.schemas.user import (
    UserResponse,
    UserRoleUpdate,
)


router = APIRouter(
    prefix="/admin",
    tags=["Administration"],
    responses={
        401: {
            "description": "Authentication required"
        },
        403: {
            "description": "Insufficient permissions"
        },
    },
)


UserId = Annotated[
    int,
    Path(ge=1, le=2147483647),
]


@router.get(
    "/users",
    response_model=list[UserResponse],
    summary="Get all users",
)
async def list_users(
    current_user: AdminUserDep,
    user_service: UserServiceDep,
) -> list[UserResponse]:

    users = await user_service.list_users(
        current_user
    )

    return [
        UserResponse.model_validate(user)
        for user in users
    ]


@router.put(
    "/users/{user_id}/role",
    response_model=UserResponse,
    summary="Update user role",
    responses={
        404: {
            "description": "User not found"
        },
    },
)
async def update_user_role(
    user_id: UserId,
    data: UserRoleUpdate,
    current_user: AdminUserDep,
    user_service: UserServiceDep,
) -> UserResponse:

    user = await user_service.update_role(
        current_user,
        user_id,
        data.role,
    )

    return UserResponse.model_validate(user)
