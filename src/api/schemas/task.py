from datetime import datetime, timezone
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from src.models.enums import TaskStatus, TaskPriority


TaskTitle = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=255,
    ),
]

TaskDescription = Annotated[
    str,
    StringConstraints(
        max_length=10000,
    ),
]


class TaskCreate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    title: TaskTitle
    description: TaskDescription | None = None

    status: TaskStatus = TaskStatus.PENDING
    priority: TaskPriority = TaskPriority.MEDIUM

    deadline: datetime | None = None

    @field_validator("deadline")
    @classmethod
    def normalize_deadline(
        cls,
        value: datetime | None,
    ) -> datetime | None:

        if value is None:
            return None

        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)


class TaskUpdate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    title: TaskTitle | None = None
    description: TaskDescription | None = None

    status: TaskStatus | None = None
    priority: TaskPriority | None = None

    deadline: datetime | None = None

    @field_validator("title", "status", "priority")
    @classmethod
    def forbid_null(cls, value):

        if value is None:
            raise ValueError(
                "This field cannot be null"
            )

        return value

    @field_validator("deadline")
    @classmethod
    def normalize_deadline(
        cls,
        value: datetime | None,
    ) -> datetime | None:

        if value is None:
            return None

        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def validate_non_empty_update(self):

        if not self.model_fields_set:
            raise ValueError(
                "At least one field must be provided"
            )

        return self


class TaskResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True,
    )

    id: int
    title: str
    description: str | None

    status: TaskStatus
    priority: TaskPriority

    deadline: datetime | None
    user_id: int

    created_at: datetime
    updated_at: datetime


class TaskListResponse(BaseModel):

    items: list[TaskResponse]

    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
