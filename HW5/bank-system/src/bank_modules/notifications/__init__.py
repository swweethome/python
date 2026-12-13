import logging
from pathlib import Path

from core.module import BankModule, ModuleContext


class NotificationService:
    def __init__(self, ctx):
        config = ctx.config.get("notifications", {})

        self.email_enabled = config.get("email", True)
        self.sms_enabled = config.get("sms", True)

        path = Path(
            config.get("log_file", "bank.log")
        )

        path.parent.mkdir(parents=True, exist_ok=True)

        self.logger = logging.getLogger(
            f"bank.notifications.{id(self)}"
        )

        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False

        handler = logging.FileHandler(
            path,
            encoding="utf-8"
        )

        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)s | %(message)s"
            )
        )

        self.logger.addHandler(handler)

    def notify(self, event, payload):
        messages = {
            "user.registered": "Пользователь зарегистрирован",
            "account.opened": "Открыт новый счёт",
            "account.closed": "Счёт закрыт",
            "money.deposited": "Счёт пополнен",
            "money.withdrawn": "Выполнено снятие средств",
            "transfer.completed": "Перевод выполнен",
            "transfer.rejected": "Перевод отклонён",
            "fraud.detected": "Обнаружена подозрительная операция",
            "operation.reversed": "Операция отменена",
            "fee.charged": "Комиссия списана",
            "user.logged_in": "Выполнен вход в систему"
        }

        message = messages.get(event, event)

        self.logger.info(
            "%s | %s",
            message,
            payload
        )

        print(f"[LOG] {message}")

        if self.email_enabled:
            print(f"[EMAIL] {message}")

        if self.sms_enabled:
            print(f"[SMS] {message}")

    def close(self):
        for handler in list(self.logger.handlers):
            handler.close()
            self.logger.removeHandler(handler)


class NotificationsModule(BankModule):
    name = "notifications"

    def initialize(self, ctx: ModuleContext):
        self.service = NotificationService(ctx)

        events = (
            "user.registered",
            "user.logged_in",
            "account.opened",
            "account.closed",
            "money.deposited",
            "money.withdrawn",
            "transfer.completed",
            "transfer.rejected",
            "fraud.detected",
            "operation.reversed",
            "fee.charged"
        )

        for event in events:
            ctx.events.subscribe(
                event,
                lambda payload, event=event:
                self.service.notify(event, payload)
            )

    def shutdown(self):
        self.service.close()