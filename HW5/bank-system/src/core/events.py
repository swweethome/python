from collections import defaultdict
from typing import Callable, Any


class OperationRejected(Exception):
    pass


class EventBus:
    def __init__(self):
        self._subscribers = defaultdict(list)

    def subscribe(
        self,
        event: str,
        handler: Callable[[dict[str, Any]], None]
    ) -> None:
        self._subscribers[event].append(handler)

    def unsubscribe(self, event: str, handler: Callable) -> None:
        if handler in self._subscribers[event]:
            self._subscribers[event].remove(handler)

    def publish(
        self,
        event: str,
        payload: dict[str, Any]
    ) -> None:
        for handler in list(self._subscribers.get(event, [])):
            handler(payload)