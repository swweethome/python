import logging

from fastapi import FastAPI

from app.config import DB_PATH

from app.repositories.audit_repository import (
    AuditRepository
)

from app.services.audit_service import AuditService

from app.api.routes import build_router


logging.basicConfig(level=logging.INFO)

repository = AuditRepository(DB_PATH)
service = AuditService(repository)


app = FastAPI(
    title="Bank Audit Service",
    description="Сервис аудита действий сотрудников банка",
    version="1.0.0"
)

app.include_router(build_router(service))


@app.get("/health", tags=["Система"])
def health():
    return {
        "status": "ok",
        "service": "audit-service"
    }