from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from core.registry import Registry
from core.events import EventBus
from core.cli import CommandRegistry


@dataclass
class ModuleContext:
    registry: Registry
    events: EventBus
    commands: CommandRegistry
    config: dict[str, Any]


class BankModule(ABC):
    name: str

    @abstractmethod
    def initialize(self, ctx: ModuleContext) -> None:
        pass

    def start(self) -> None:
        pass

    def shutdown(self) -> None:
        pass