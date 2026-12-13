from decimal import Decimal
from datetime import datetime, timezone, timedelta
from uuid import uuid4

from core.module import BankModule, ModuleContext
from core.events import OperationRejected
from core.protocols import Repository


class FraudService:
    def __init__(self, ctx):
        self.ctx = ctx

        config = ctx.config.get("fraud_control", {})

        self.max_amount = Decimal(
            str(config.get("max_amount", 50000))
        )

        self.max_operations = int(
            config.get("max_operations", 5)
        )

        self.window_seconds = int(
            config.get("window_seconds", 60)
        )

    @property
    def repository(self):
        return self.ctx.registry.get(Repository)

    def reject(self, payload, operation, reason):
        self.ctx.events.publish(
            "fraud.detected",
            {
                "user_id": payload["user_id"],
                "operation": operation,
                "reason": reason,
                "ts": datetime.now(timezone.utc).isoformat()
            }
        )

        raise OperationRejected(reason)

    def check(self, payload, operation):
        amount = Decimal(payload["amount"])
        user_id = payload["user_id"]

        if amount > self.max_amount:
            self.reject(
                payload,
                operation,
                "Подозрительно большая сумма операции"
            )

        now = datetime.now(timezone.utc)

        threshold = now - timedelta(
            seconds=self.window_seconds
        )

        recent = [
            item
            for item in self.repository.list("fraud_operations")
            if item["user_id"] == user_id
            and datetime.fromisoformat(item["ts"]) >= threshold
        ]

        if len(recent) >= self.max_operations:
            self.reject(
                payload,
                operation,
                "Слишком много операций за короткое время"
            )

    def check_deposit(self, payload):
        self.check(payload, "deposit")

    def check_withdrawal(self, payload):
        self.check(payload, "withdrawal")

    def check_transfer(self, payload):
        self.check(payload, "transfer")

    def record(self, payload):
        self.repository.save(
            "fraud_operations",
            payload["operation_id"],
            {
                "user_id": payload["user_id"],
                "ts": payload["ts"]
            }
        )

    def on_login(self, payload):
        self.repository.save(
            "login_history",
            uuid4().hex,
            payload
        )


class FraudControlModule(BankModule):
    name = "fraud_control"

    def initialize(self, ctx: ModuleContext):
        service = FraudService(ctx)

        ctx.events.subscribe(
            "deposit.requested",
            service.check_deposit
        )

        ctx.events.subscribe(
            "withdrawal.requested",
            service.check_withdrawal
        )

        ctx.events.subscribe(
            "transfer.requested",
            service.check_transfer
        )

        ctx.events.subscribe(
            "user.logged_in",
            service.on_login
        )

        for event in (
            "money.deposited",
            "money.withdrawn",
            "transfer.completed"
        ):
            ctx.events.subscribe(event, service.record)