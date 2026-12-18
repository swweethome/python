from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TaskStatus(str, Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    ON_REVIEW = "on_review"
    DONE = "done"
    REJECTED = "rejected"


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=10000)
    to_department: int = Field(gt=0)
    assignee: int | None = Field(default=None, gt=0)
    priority: Priority = Priority.MEDIUM
    deadline: datetime | None = None


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(
        default=None, min_length=1, max_length=200
    )
    description: str | None = Field(
        default=None, min_length=1, max_length=10000
    )
    assignee: int | None = Field(default=None, gt=0)
    priority: Priority | None = None
    deadline: datetime | None = None


class StatusUpdate(BaseModel):
    status: TaskStatus
    comment: str | None = Field(
        default=None, max_length=4000
    )


class TaskTransfer(BaseModel):
    to_department: int = Field(gt=0)
    assignee: int | None = Field(default=None, gt=0)
    comment: str = Field(min_length=1, max_length=4000)


class CommentCreate(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class CommentResponse(BaseModel):
    id: int
    task_id: int
    author_id: int
    text: str
    created_at: datetime


class TaskResponse(BaseModel):
    id: int
    title: str
    description: str
    author_id: int
    from_department: int
    to_department: int
    assignee: int | None
    priority: Priority
    status: TaskStatus
    deadline: datetime | None
    created_at: datetime
    updated_at: datetime