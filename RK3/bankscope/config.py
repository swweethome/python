from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Config:
    task_url: str = "http://127.0.0.1:8101"
    notification_url: str = "http://127.0.0.1:8102"
    audit_url: str = "http://127.0.0.1:8103"

    timeout: float = 5.0
    parallelism: int = 5
    profile: str = "full"
    confirm_disposable_db: bool = False

    def __post_init__(self):
        if not 0 < self.timeout <= 60:
            raise ValueError("Тайм-аут должен быть от 0 до 60 секунд")

        if not 1 <= self.parallelism <= 10:
            raise ValueError("Параллелизм должен быть от 1 до 10")

        if self.profile not in ("safe", "full"):
            raise ValueError("Неизвестный профиль проверок")

        for url in self.services.values():
            parsed = urlsplit(url)

            if parsed.scheme != "http":
                raise ValueError("Ожидается HTTP-адрес")

            if parsed.hostname not in ("localhost", "127.0.0.1"):
                raise ValueError(
                    "Разрешён только локальный испытательный стенд"
                )

            if parsed.username or parsed.password:
                raise ValueError("Учётные данные в URL запрещены")

    @property
    def services(self):
        return {
            "task": self.task_url,
            "notification": self.notification_url,
            "audit": self.audit_url,
        }

    @property
    def mutations_allowed(self):
        return (
            self.profile == "full"
            and self.confirm_disposable_db
        )