from fastapi import APIRouter, Depends

from app.schemas.task import (
    TaskCreate,
    TaskUpdate,
    TaskResponse,
    TaskStatus,
    Priority,
    StatusUpdate,
    TaskTransfer,
    CommentCreate,
    CommentResponse
)


def build_tasks_router(service, current_user):
    router = APIRouter(
        prefix="/tasks",
        tags=["Задачи"]
    )

    @router.post(
        "",
        status_code=201,
        response_model=TaskResponse
    )
    async def create_task(
        data: TaskCreate,
        user=Depends(current_user)
    ):
        return await service.create(data, user)

    @router.get("", response_model=list[TaskResponse])
    def get_tasks(
        from_department: int | None = None,
        to_department: int | None = None,
        status: TaskStatus | None = None,
        priority: Priority | None = None,
        assignee: int | None = None,
        author_id: int | None = None,
        user=Depends(current_user)
    ):
        filters = {
            "from_department": from_department,
            "to_department": to_department,
            "status": status.value if status else None,
            "priority": priority.value if priority else None,
            "assignee": assignee,
            "author_id": author_id
        }

        return service.get_tasks(filters, user)

    @router.get(
        "/{task_id}",
        response_model=TaskResponse
    )
    def get_task(
        task_id: int,
        user=Depends(current_user)
    ):
        return service.get_task(task_id, user)

    @router.patch(
        "/{task_id}",
        response_model=TaskResponse
    )
    async def update_task(
        task_id: int,
        data: TaskUpdate,
        user=Depends(current_user)
    ):
        return await service.update(
            task_id,
            data,
            user
        )

    @router.post(
        "/{task_id}/status",
        response_model=TaskResponse
    )
    async def change_status(
        task_id: int,
        data: StatusUpdate,
        user=Depends(current_user)
    ):
        return await service.change_status(
            task_id,
            data,
            user
        )

    @router.post(
        "/{task_id}/transfer",
        response_model=TaskResponse
    )
    async def transfer_task(
        task_id: int,
        data: TaskTransfer,
        user=Depends(current_user)
    ):
        return await service.transfer(
            task_id,
            data,
            user
        )

    @router.post(
        "/{task_id}/comments",
        status_code=201,
        response_model=CommentResponse
    )
    async def add_comment(
        task_id: int,
        data: CommentCreate,
        user=Depends(current_user)
    ):
        return await service.add_comment(
            task_id,
            data,
            user
        )

    @router.get(
        "/{task_id}/comments",
        response_model=list[CommentResponse]
    )
    def get_comments(
        task_id: int,
        user=Depends(current_user)
    ):
        return service.get_comments(
            task_id,
            user
        )

    return router