from decimal import Decimal
from datetime import datetime, timezone

from core.module import BankModule, ModuleContext
from core.events import OperationRejected
from core.protocols import Repository


class LimitService:
    def __init__(self, ctx):
        self.ctx = ctx

        config = ctx.config.get("limits", {})

        self.daily = Decimal(
            str(config.get("daily", 100000))
        )

        self.monthly = Decimal(
            str(config.get("monthly", 1000000))
        )

    @property
    def repository(self):
        return self.ctx.registry.get(Repository)

    def check(self, payload):
        user_id = payload["user_id"]
        amount = Decimal(payload["amount"])

        now = datetime.now(timezone.utc)

        daily_total = Decimal("0")
        monthly_total = Decimal("0")

        for operation in self.repository.list("limit_operations"):
            if operation["user_id"] != user_id:
                continue

            ts = datetime.fromisoformat(operation["ts"])
            value = Decimal(operation["amount"])

            if ts.date() == now.date():
                daily_total += value

            if ts.year == now.year and ts.month == now.month:
                monthly_total += value

        if daily_total + amount > self.daily:
            raise OperationRejected(
                "Превышен дневной лимит операций"
            )

        if monthly_total + amount > self.monthly:
            raise OperationRejected(
                "Превышен месячный лимит операций"
            )

    def record(self, payload):
        self.repository.save(
            "limit_operations",
            payload["operation_id"],
            {
                "user_id": payload["user_id"],
                "amount": payload["amount"],
                "ts": payload["ts"]
            }
        )


class LimitsModule(BankModule):
    name = "limits"

    def initialize(self, ctx: ModuleContext):
        service = LimitService(ctx)

        for event in (
            "deposit.requested",
            "withdrawal.requested",
            "transfer.requested"
        ):
            ctx.events.subscribe(event, service.check)

        for event in (
            "money.deposited",
            "money.withdrawn",
            "transfer.completed"
        ):
            ctx.events.subscribe(event, service.record)