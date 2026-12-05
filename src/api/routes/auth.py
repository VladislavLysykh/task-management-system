from fastapi import APIRouter, status

from src.api.dependencies import (
    UserServiceDep,
    CurrentUserDep,
)
from src.api.schemas.user import (
    UserRegister,
    UserLogin,
    UserResponse,
    TokenResponse,
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Register a new user",
    responses={
        409: {"description": "Email already registered"},
        422: {"description": "Validation error"},
    },
)
async def register(
    data: UserRegister,
    user_service: UserServiceDep,
) -> UserResponse:

    user = await user_service.register(
        email=data.email,
        password=data.password.get_secret_value(),
        name=data.name,
    )

    return UserResponse.model_validate(user)


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user",
    responses={
        401: {"description": "Invalid email or password"},
        422: {"description": "Validation error"},
    },
)
async def login(
    data: UserLogin,
    user_service: UserServiceDep,
) -> TokenResponse:

    token = await user_service.login(
        email=data.email,
        password=data.password.get_secret_value(),
    )

    return TokenResponse(
        access_token=token,
    )


@router.get(
    "/profile",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current user profile",
    responses={
        401: {"description": "Authentication required"},
    },
)
async def profile(
    current_user: CurrentUserDep,
) -> UserResponse:

    return UserResponse.model_validate(
        current_user
    )
