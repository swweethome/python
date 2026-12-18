from fastapi import APIRouter, Depends

from app.schemas.audit import (
    EventCreate,
    AuditResponse
)

from app.security import (
    verify_service_token,
    require_admin
)


def build_router(service):
    router = APIRouter()

    @router.post(
        "/events",
        status_code=201,
        response_model=AuditResponse,
        tags=["События"]
    )
    def receive_event(
        event: EventCreate,
        authorized=Depends(verify_service_token)
    ):
        return service.process_event(event)

    @router.get(
        "/audit",
        response_model=list[AuditResponse],
        tags=["Аудит"]
    )
    def get_audit(
        task_id: int | None = None,
        actor: int | None = None,
        action: str | None = None,
        user=Depends(require_admin)
    ):
        return service.get_audit(
            task_id=task_id,
            actor=actor,
            action=action
        )

    return router