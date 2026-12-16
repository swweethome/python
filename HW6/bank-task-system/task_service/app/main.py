import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone, timedelta

from fastapi import FastAPI

from app.config import (
    DB_PATH,
    NOTIFICATION_URL,
    AUDIT_URL,
    HTTP_TIMEOUT,
    SERVICE_API_KEY,
    DEADLINE_SCAN_SECONDS
)

from app.repositories.directory_repository import DirectoryRepository
from app.repositories.task_repository import TaskRepository

from app.services.auth_service import AuthService
from app.services.directory_service import DirectoryService
from app.services.event_service import EventService
from app.services.task_service import TaskService

from app.api.auth import build_auth_router
from app.api.departments import build_departments_router
from app.api.employees import build_employees_router
from app.api.tasks import build_tasks_router


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

directory_repository = DirectoryRepository(DB_PATH)
task_repository = TaskRepository(DB_PATH)

auth_service = AuthService(directory_repository)
directory_service = DirectoryService(directory_repository)

event_service = EventService(
    notification_url=NOTIFICATION_URL,
    audit_url=AUDIT_URL,
    timeout=HTTP_TIMEOUT,
    service_api_key=SERVICE_API_KEY
)

task_service = TaskService(
    task_repository,
    directory_repository,
    event_service
)

notified_deadlines = set()


async def scan_deadlines():
    while True:
        try:
            current_time = datetime.now(timezone.utc)

            for task in task_repository.get_all():
                if task["status"] in ("done", "rejected"):
                    continue

                if not task["deadline"]:
                    continue

                deadline = datetime.fromisoformat(
                    task["deadline"].replace("Z", "+00:00")
                )

                if deadline.tzinfo is None:
                    deadline = deadline.replace(
                        tzinfo=timezone.utc
                    )

                remaining = deadline - current_time

                key = (task["id"], task["deadline"])

                if (
                    timedelta(0) < remaining <= timedelta(hours=24)
                    and key not in notified_deadlines
                ):
                    result = await event_service.emit(
                        event_type="deadline_near",
                        task=task,
                        actor=None,
                        new_value={
                            "deadline": task["deadline"]
                        },
                        message=(
                            f"До срока выполнения задачи "
                            f"№{task['id']} осталось менее 24 часов"
                        )
                    )

                    if result.get("notification"):
                        notified_deadlines.add(key)

        except Exception:
            logger.exception(
                "Ошибка проверки дедлайнов"
            )

        await asyncio.sleep(DEADLINE_SCAN_SECONDS)


@asynccontextmanager
async def lifespan(app):
    auth_service.bootstrap()

    deadline_worker = asyncio.create_task(
        scan_deadlines()
    )

    logger.info("Task Service запущен")

    try:
        yield
    finally:
        deadline_worker.cancel()

        with suppress(asyncio.CancelledError):
            await deadline_worker

        logger.info("Task Service остановлен")


app = FastAPI(
    title="Bank Task Service",
    description=(
        "Сервис управления межотдельскими "
        "задачами банка"
    ),
    version="1.0.0",
    lifespan=lifespan
)


auth_router, current_user = build_auth_router(
    auth_service
)

app.include_router(auth_router)

app.include_router(
    build_departments_router(
        directory_service,
        current_user
    )
)

app.include_router(
    build_employees_router(
        directory_service,
        current_user
    )
)

app.include_router(
    build_tasks_router(
        task_service,
        current_user
    )
)


@app.get("/health", tags=["Система"])
def health():
    return {
        "status": "ok",
        "service": "task-service"
    }