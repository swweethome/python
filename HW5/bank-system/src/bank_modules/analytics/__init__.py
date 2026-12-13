from decimal import Decimal
from collections import defaultdict

from core.module import BankModule, ModuleContext
from core.protocols import Repository, AuthAPI


class AnalyticsService:
    def __init__(self, ctx):
        self.ctx = ctx

    @property
    def repository(self):
        return self.ctx.registry.get(Repository)

    def record(self, event, payload):
        record = dict(payload)

        record["event"] = event
        record["reversed"] = False

        self.repository.save(
            "analytics_operations",
            record["operation_id"],
            record
        )

    def reverse(self, payload):
        operation_id = payload["operation_id"]

        record = self.repository.get(
            "analytics_operations",
            operation_id
        )

        if record is not None:
            record["reversed"] = True

            self.repository.save(
                "analytics_operations",
                operation_id,
                record
            )

    def user_operations(self):
        auth = self.ctx.registry.get(AuthAPI)
        user = auth.current_user()

        return [
            record
            for record in self.repository.list("analytics_operations")
            if record["user_id"] == user["user_id"]
            and not record["reversed"]
        ]

    def statistics(self):
        records = self.user_operations()

        deposited = Decimal("0")
        withdrawn = Decimal("0")
        transferred = Decimal("0")
        fees = Decimal("0")

        categories = defaultdict(lambda: Decimal("0"))

        for record in records:
            amount = Decimal(record["amount"])
            event = record["event"]

            if event == "money.deposited":
                deposited += amount

            elif event == "money.withdrawn":
                withdrawn += amount
                categories["Снятие наличных"] += amount

            elif event == "transfer.completed":
                transferred += amount

                fee = Decimal(str(record.get("fee", "0")))
                fees += fee

                categories["Переводы"] += amount
                categories["Комиссии"] += fee

        return {
            "operations": len(records),
            "deposited": str(deposited),
            "withdrawn": str(withdrawn),
            "transferred": str(transferred),
            "fees": str(fees),
            "total_outgoing": str(
                withdrawn + transferred + fees
            ),
            "categories": {
                key: str(value)
                for key, value in categories.items()
            }
        }

    def top(self, count="5"):
        count = int(count)

        if count <= 0:
            raise ValueError("Количество должно быть больше нуля")

        records = self.user_operations()

        return sorted(
            records,
            key=lambda record: Decimal(record["amount"]),
            reverse=True
        )[:count]


class AnalyticsModule(BankModule):
    name = "analytics"

    def initialize(self, ctx: ModuleContext):
        service = AnalyticsService(ctx)

        for event in (
            "money.deposited",
            "money.withdrawn",
            "transfer.completed"
        ):
            ctx.events.subscribe(
                event,
                lambda payload, event=event:
                service.record(event, payload)
            )

        ctx.events.subscribe(
            "operation.reversed",
            service.reverse
        )

        ctx.commands.register(
            "analytics",
            service.statistics,
            "analytics — статистика операций"
        )

        ctx.commands.register(
            "top_operations",
            service.top,
            "top_operations [count]"
        )