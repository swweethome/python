import logging

from fastapi import FastAPI

from app.config import DB_PATH

from app.repositories.notification_repository import (
    NotificationRepository
)

from app.services.notification_service import (
    NotificationService
)

from app.api.routes import build_router


logging.basicConfig(level=logging.INFO)

repository = NotificationRepository(DB_PATH)
service = NotificationService(repository)


app = FastAPI(
    title="Bank Notification Service",
    description="Сервис уведомлений сотрудников банка",
    version="1.0.0"
)

app.include_router(build_router(service))


@app.get("/health", tags=["Система"])
def health():
    return {
        "status": "ok",
        "service": "notification-service"
    }