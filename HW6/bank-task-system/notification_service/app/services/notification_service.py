import logging

from fastapi import HTTPException


logger = logging.getLogger(__name__)


SUPPORTED_EVENTS = {
    "task_created",
    "task_updated",
    "status_changed",
    "comment_added",
    "deadline_near"
}


class NotificationService:
    def __init__(self, repository):
        self.repository = repository

    def process_event(self, event):
        if event.event_type not in SUPPORTED_EVENTS:
            raise HTTPException(
                status_code=400,
                detail="Неизвестный тип события"
            )

        notification = self.repository.add({
            "event_id": event.event_id,
            "event_type": event.event_type,
            "task_id": event.task_id,
            "recipient": event.recipient,
            "department": event.department,
            "message": event.message,
            "created_at": event.timestamp.isoformat()
        })

        logger.info(
            "Уведомление №%s, отдел %s: %s",
            notification["id"],
            notification["department"],
            notification["message"]
        )

        return notification

    @staticmethod
    def can_view(notification, user):
        if user["role"] == "admin":
            return True

        if notification["recipient"] == user["id"]:
            return True

        if notification["department"] != user["department_id"]:
            return False

        return (
            user["role"] == "manager"
            or notification["recipient"] is None
        )

    def get_notifications(
        self,
        user,
        department=None,
        recipient=None,
        is_read=None
    ):
        notifications = self.repository.get_all(
            department=department,
            recipient=recipient,
            is_read=is_read
        )

        return [
            notification
            for notification in notifications
            if self.can_view(notification, user)
        ]

    def mark_as_read(self, notification_id, user):
        notification = self.repository.get_by_id(
            notification_id
        )

        if not notification:
            raise HTTPException(
                status_code=404,
                detail="Уведомление не найдено"
            )

        if not self.can_view(notification, user):
            raise HTTPException(
                status_code=403,
                detail="Нет доступа к уведомлению"
            )

        return self.repository.mark_as_read(
            notification_id
        )