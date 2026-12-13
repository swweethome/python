from typing import TypeVar, cast

T = TypeVar("T")


class Registry:
    def __init__(self):
        self._services: dict[type, object] = {}

    def register(self, protocol: type[T], service: T) -> None:
        if protocol in self._services:
            raise ValueError(
                f"Сервис {protocol.__name__} уже зарегистрирован"
            )

        self._services[protocol] = service

    def get(self, protocol: type[T]) -> T:
        if protocol not in self._services:
            raise LookupError(
                f"Сервис {protocol.__name__} не зарегистрирован"
            )

        return cast(T, self._services[protocol])

    def has(self, protocol: type) -> bool:
        return protocol in self._services