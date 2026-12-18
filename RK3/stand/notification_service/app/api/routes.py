from fastapi import APIRouter, Depends

from app.schemas.notification import (
    EventCreate,
    NotificationResponse
)

from app.security import (
    verify_service_token,
    get_current_user
)


def build_router(service):
    router = APIRouter()

    @router.post(
        "/events",
        status_code=201,
        response_model=NotificationResponse,
        tags=["События"]
    )
    def receive_event(
        event: EventCreate,
        authorized=Depends(verify_service_token)
    ):
        return service.process_event(event)

    @router.get(
        "/notifications",
        response_model=list[NotificationResponse],
        tags=["Уведомления"]
    )
    def get_notifications(
        department: int | None = None,
        recipient: int | None = None,
        is_read: bool | None = None,
        user=Depends(get_current_user)
    ):
        return service.get_notifications(
            user=user,
            department=department,
            recipient=recipient,
            is_read=is_read
        )

    @router.post(
        "/notifications/{notification_id}/read",
        response_model=NotificationResponse,
        tags=["Уведомления"]
    )
    def mark_as_read(
        notification_id: int,
        user=Depends(get_current_user)
    ):
        return service.mark_as_read(
            notification_id,
            user
        )

    return router