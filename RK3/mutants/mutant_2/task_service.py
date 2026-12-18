from datetime import datetime, timezone

from fastapi import HTTPException


TRANSITIONS = {
    "new": {"in_progress"},
    "in_progress": {"on_review", "rejected"},
    "on_review": {"done", "rejected"},
    "done": set(),
    "rejected": set()
}

FINAL_STATUSES = {"done", "rejected"}


def now():
    return datetime.now(timezone.utc).isoformat()


class TaskService:
    def __init__(
        self,
        task_repository,
        directory_repository,
        event_service
    ):
        self.repository = task_repository
        self.directory = directory_repository
        self.events = event_service

    def get_existing_task(self, task_id):
        task = self.repository.get_by_id(task_id)

        if not task:
            raise HTTPException(
                status_code=404,
                detail="Задача не найдена"
            )

        return task

    def can_view(self, task, user):
        if user["role"] == "admin":
            return True

        if user["id"] in (
            task["author_id"],
            task["assignee"]
        ):
            return True

        return user["department_id"] in (
            task["from_department"],
            task["to_department"]
        )

    def require_view(self, task, user):
        if not self.can_view(task, user):
            raise HTTPException(
                status_code=403,
                detail="Нет доступа к задаче"
            )

    def can_manage(self, task, user):
        if user["role"] == "admin":
            return True

        if user["id"] == task["author_id"]:
            return True

        return (
            user["role"] == "manager"
            and user["department_id"] in (
                task["from_department"],
                task["to_department"]
            )
        )

    def require_manage(self, task, user):
        if not self.can_manage(task, user):
            raise HTTPException(
                status_code=403,
                detail="Недостаточно прав для изменения задачи"
            )

    def require_active_task(self, task):
        if task["status"] in FINAL_STATUSES:
            raise HTTPException(
                status_code=409,
                detail="Задача уже завершена или отклонена"
            )

    def validate_department(self, department_id):
        department = self.directory.get_department(
            department_id
        )

        if not department:
            raise HTTPException(
                status_code=404,
                detail="Отдел не найден"
            )

        return department

    def validate_assignee(self, assignee, department_id):
        if assignee is None:
            return

        employee = self.directory.get_employee(assignee)

        if not employee:
            raise HTTPException(
                status_code=404,
                detail="Исполнитель не найден"
            )

        if not employee["is_active"]:
            raise HTTPException(
                status_code=400,
                detail="Исполнитель деактивирован"
            )

        if employee["department_id"] != department_id:
            raise HTTPException(
                status_code=400,
                detail="Исполнитель принадлежит другому отделу"
            )

    async def create(self, data, user):
        self.validate_department(data.to_department)

        self.validate_assignee(
            data.assignee,
            data.to_department
        )

        task_data = data.model_dump(mode="json")
        timestamp = now()

        task_data.update({
            "author_id": user["id"],
            "from_department": user["department_id"],
            "status": "new",
            "created_at": timestamp,
            "updated_at": timestamp
        })

        task = self.repository.add(task_data)

        await self.events.emit(
            event_type="task_created",
            task=task,
            actor=user["id"],
            new_value=task,
            message=f"Создана задача №{task['id']}"
        )

        return task

    def get_task(self, task_id, user):
        task = self.get_existing_task(task_id)
        self.require_view(task, user)

        return task

    def get_tasks(self, filters, user):
        tasks = self.repository.get_all(filters)

        return [
            task for task in tasks
            if self.can_view(task, user)
        ]

    async def update(self, task_id, data, user):
        task = self.get_existing_task(task_id)

        self.require_manage(task, user)
        self.require_active_task(task)

        changes = data.model_dump(
            exclude_unset=True,
            mode="json"
        )

        if not changes:
            return task

        for field in ("title", "description", "priority"):
            if field in changes and changes[field] is None:
                raise HTTPException(
                    status_code=422,
                    detail=f"Поле {field} не может быть null"
                )

        if "assignee" in changes:
            self.validate_assignee(
                changes["assignee"],
                task["to_department"]
            )

        changes["updated_at"] = now()

        updated = self.repository.update(
            task_id,
            changes
        )

        await self.events.emit(
            event_type="task_updated",
            task=updated,
            actor=user["id"],
            old_value=task,
            new_value=updated,
            message=f"Изменена задача №{task_id}"
        )

        return updated

    async def change_status(self, task_id, data, user):
        task = self.get_existing_task(task_id)

        self.require_view(task, user)
        self.require_active_task(task)

        old_status = task["status"]
        new_status = data.status.value

        if new_status not in TRANSITIONS[old_status]:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Недопустимый переход: "
                    f"{old_status} -> {new_status}"
                )
            )

        is_target_employee = (
            user["department_id"] == task["to_department"]
        )

        is_assignee = (
            user["id"] == task["assignee"]
        )

        is_target_manager = (
            user["role"] == "manager"
            and is_target_employee
        )

        is_author = (
            user["id"] == task["author_id"]
        )

        is_source_manager = (
            user["role"] == "manager"
            and user["department_id"] == task["from_department"]
        )

        changes = {
            "status": new_status,
            "updated_at": now()
        }

        if new_status == "in_progress":
            if not (
                is_target_employee
                and (
                    task["assignee"] is None
                    or is_assignee
                )
            ):
                raise HTTPException(
                    status_code=403,
                    detail="Задачу должен принять сотрудник целевого отдела"
                )

            if task["assignee"] is None:
                changes["assignee"] = user["id"]

        elif new_status == "on_review":
            if not (is_assignee or is_target_manager):
                raise HTTPException(
                    status_code=403,
                    detail="Нет права отправить задачу на проверку"
                )

        elif new_status == "done":
            if not (is_author or is_source_manager):
                raise HTTPException(
                    status_code=403,
                    detail="Закрыть задачу может автор или менеджер отдела инициатора"
                )

        elif new_status == "rejected":
            if not (
                is_assignee
                or is_target_manager
                or is_author
                or is_source_manager
            ):
                raise HTTPException(
                    status_code=403,
                    detail="Нет права отклонить задачу"
                )

            # if not data.comment or not data.comment.strip():
            #     raise HTTPException(
            #         status_code=422,
            #         detail="При отклонении необходим комментарий"
            #     )

        updated = self.repository.update(
            task_id,
            changes
        )

        if data.comment and data.comment.strip():
            self.repository.add_comment(
                task_id,
                user["id"],
                data.comment.strip(),
                now()
            )

        await self.events.emit(
            event_type="status_changed",
            task=updated,
            actor=user["id"],
            old_value=task,
            new_value=updated,
            message=(
                f"Статус задачи №{task_id}: "
                f"{old_status} -> {new_status}"
            )
        )

        return updated

    async def transfer(self, task_id, data, user):
        task = self.get_existing_task(task_id)

        self.require_manage(task, user)
        self.require_active_task(task)

        self.validate_department(data.to_department)

        if data.to_department == task["to_department"]:
            raise HTTPException(
                status_code=400,
                detail="Необходимо выбрать другой отдел"
            )

        self.validate_assignee(
            data.assignee,
            data.to_department
        )

        if not data.comment.strip():
            raise HTTPException(
                status_code=422,
                detail="Необходимо указать причину передачи"
            )

        updated = self.repository.update(
            task_id,
            {
                "to_department": data.to_department,
                "assignee": data.assignee,
                "status": "new",
                "updated_at": now()
            }
        )

        self.repository.add_comment(
            task_id,
            user["id"],
            data.comment.strip(),
            now()
        )

        await self.events.emit(
            event_type="status_changed",
            task=updated,
            actor=user["id"],
            old_value=task,
            new_value=updated,
            message=f"Задача №{task_id} передана в другой отдел"
        )

        return updated

    async def add_comment(self, task_id, data, user):
        task = self.get_existing_task(task_id)

        self.require_view(task, user)

        if not data.text.strip():
            raise HTTPException(
                status_code=422,
                detail="Комментарий не может быть пустым"
            )

        comment = self.repository.add_comment(
            task_id,
            user["id"],
            data.text.strip(),
            now()
        )

        await self.events.emit(
            event_type="comment_added",
            task=task,
            actor=user["id"],
            new_value=comment,
            message=f"Добавлен комментарий к задаче №{task_id}"
        )

        return comment

    def get_comments(self, task_id, user):
        task = self.get_existing_task(task_id)
        self.require_view(task, user)

        return self.repository.get_comments(task_id)