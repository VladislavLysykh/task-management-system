from typing import Annotated

from fastapi import (
    APIRouter,
    Path,
    Query,
    Response,
    status,
)

from src.api.dependencies import (
    CurrentUserDep,
    TaskServiceDep,
)
from src.api.schemas.task import (
    TaskCreate,
    TaskUpdate,
    TaskResponse,
    TaskListResponse,
)
from src.models.enums import TaskStatus, TaskPriority

from fastapi import BackgroundTasks

from src.notifications.email import send_task_created_email

router = APIRouter(
    prefix="/tasks",
    tags=["Tasks"],
    responses={
        401: {"description": "Authentication required"},
    },
)


TaskId = Annotated[
    int,
    Path(ge=1, le=2147483647),
]


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_200_OK,
    summary="Create a new task",
)
@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_200_OK,
    summary="Create a new task",
)
async def create_task(
    data: TaskCreate,
    current_user: CurrentUserDep,
    task_service: TaskServiceDep,
    background_tasks: BackgroundTasks,
) -> TaskResponse:

    task = await task_service.create(
        current_user,
        **data.model_dump(),
    )

    response = TaskResponse.model_validate(task)

    background_tasks.add_task(
        send_task_created_email,
        recipient=current_user.email,
        task_id=task.id,
        task_title=task.title,
    )

    return response



@router.get(
    "",
    response_model=TaskListResponse,
    summary="Get tasks with pagination and filters",
)
async def list_tasks(
    current_user: CurrentUserDep,
    task_service: TaskServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: TaskStatus | None = None,
    priority: TaskPriority | None = None,
) -> TaskListResponse:

    tasks, total = await task_service.list_tasks(
        current_user,
        page=page,
        page_size=page_size,
        status=status,
        priority=priority,
    )

    return TaskListResponse(
        items=[
            TaskResponse.model_validate(task)
            for task in tasks
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Get task by ID",
    responses={
        404: {"description": "Task not found"},
    },
)
async def get_task(
    task_id: TaskId,
    current_user: CurrentUserDep,
    task_service: TaskServiceDep,
) -> TaskResponse:

    task = await task_service.get_by_id(
        current_user,
        task_id,
    )

    return TaskResponse.model_validate(task)


@router.put(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Update task",
    responses={
        404: {"description": "Task not found"},
    },
)
async def update_task(
    task_id: TaskId,
    data: TaskUpdate,
    current_user: CurrentUserDep,
    task_service: TaskServiceDep,
) -> TaskResponse:

    changes = data.model_dump(
        exclude_unset=True,
    )

    task = await task_service.update(
        current_user,
        task_id,
        changes,
    )

    return TaskResponse.model_validate(task)


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete task",
    responses={
        404: {"description": "Task not found"},
    },
)
async def delete_task(
    task_id: TaskId,
    current_user: CurrentUserDep,
    task_service: TaskServiceDep,
) -> Response:

    await task_service.delete(
        current_user,
        task_id,
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT,
    )
