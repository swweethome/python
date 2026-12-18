from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class EventCreate(BaseModel):
    event_id: str
    event_type: str
    task_id: int = Field(gt=0)
    actor: int | None = None
    recipient: int | None = None
    department: int = Field(gt=0)
    message: str
    old_value: Any = None
    new_value: Any = None
    timestamp: datetime


class AuditResponse(BaseModel):
    id: int
    event_id: str
    task_id: int
    action: str
    actor: int | None
    old_value: Any = None
    new_value: Any = None
    timestamp: datetime