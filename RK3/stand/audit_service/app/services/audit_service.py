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


class AuditService:
    def __init__(self, repository):
        self.repository = repository

    def process_event(self, event):
        if event.event_type not in SUPPORTED_EVENTS:
            raise HTTPException(
                status_code=400,
                detail="Неизвестный тип события"
            )

        record = self.repository.add({
            "event_id": event.event_id,
            "task_id": event.task_id,
            "action": event.event_type,
            "actor": event.actor,
            "old_value": event.old_value,
            "new_value": event.new_value,
            "timestamp": event.timestamp.isoformat()
        })

        logger.info(
            "Аудит: задача %s, действие %s, инициатор %s",
            record["task_id"],
            record["action"],
            record["actor"]
        )

        return record

    def get_audit(
        self,
        task_id=None,
        actor=None,
        action=None
    ):
        return self.repository.get_all(
            task_id=task_id,
            actor=actor,
            action=action
        )