from typing import Callable


class CommandRegistry:
    def __init__(self):
        self._commands = {}

    def register(
        self,
        name: str,
        handler: Callable,
        description: str = ""
    ) -> None:
        if name in self._commands:
            raise ValueError(f"Команда {name} уже существует")

        self._commands[name] = (handler, description)

    def execute(self, name: str, *args):
        if name not in self._commands:
            raise ValueError(f"Неизвестная команда: {name}")

        handler, _ = self._commands[name]
        return handler(*args)

    def list_commands(self) -> dict:
        return {
            name: description
            for name, (_, description) in self._commands.items()
        }