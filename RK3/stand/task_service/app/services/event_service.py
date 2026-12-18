import asyncio
import logging
from datetime import datetime, timezone
from uuid import uuid4

import httpx


logger = logging.getLogger(__name__)


class EventService:
    def __init__(
        self,
        notification_url,
        audit_url,
        timeout=5,
        service_api_key=None
    ):
        self.urls = {
            "notification": notification_url.rstrip("/") + "/events",
            "audit": audit_url.rstrip("/") + "/events"
        }
        self.timeout = timeout
        self.headers = {}

        if service_api_key:
            self.headers["X-Service-Token"] = service_api_key

    async def send(self, client, service_name, url, event):
        try:
            response = await client.post(
                url,
                json=event,
                headers=self.headers
            )
            response.raise_for_status()

            logger.info(
                "Событие %s отправлено в %s",
                event["event_id"],
                service_name
            )

            return True

        except httpx.HTTPError as error:
            logger.error(
                "Ошибка отправки события %s в %s: %s",
                event["event_id"],
                service_name,
                error
            )

            return False

    async def emit(
        self,
        event_type,
        task,
        actor,
        old_value=None,
        new_value=None,
        message=None
    ):
        event = {
            "event_id": str(uuid4()),
            "event_type": event_type,
            "task_id": task["id"],
            "actor": actor,
            "recipient": task.get("assignee"),
            "department": task["to_department"],
            "message": message or (
                f"Задача №{task['id']}: {task['title']}"
            ),
            "old_value": old_value,
            "new_value": new_value,
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat()
        }

        async with httpx.AsyncClient(
            timeout=self.timeout
        ) as client:
            results = await asyncio.gather(
                *[
                    self.send(client, name, url, event)
                    for name, url in self.urls.items()
                ]
            )

        return dict(zip(self.urls, results))