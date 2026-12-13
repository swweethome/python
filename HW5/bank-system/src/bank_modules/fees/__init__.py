from decimal import Decimal, ROUND_HALF_UP

from core.module import BankModule, ModuleContext
from core.protocols import FeesAPI


class FeeService:
    def __init__(self, ctx):
        self.ctx = ctx

        config = ctx.config.get("fees", {})

        self.rate = Decimal(
            str(config.get("rate", "0.01"))
        )

        self.minimum = Decimal(
            str(config.get("minimum", "0"))
        )

        if not self.rate.is_finite() or self.rate < 0:
            raise ValueError("Некорректная ставка комиссии")

        if not self.minimum.is_finite() or self.minimum < 0:
            raise ValueError("Некорректная минимальная комиссия")

    def calculate(self, amount):
        amount = Decimal(str(amount))

        fee = max(
            amount * self.rate,
            self.minimum
        )

        return fee.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

    def on_transfer_requested(self, payload):
        amount = Decimal(payload["amount"])

        payload["fee"] = str(
            self.calculate(amount)
        )

    def on_transfer_completed(self, payload):
        fee = Decimal(payload["fee"])

        if fee > 0:
            self.ctx.events.publish(
                "fee.charged",
                {
                    "operation_id": payload["operation_id"],
                    "account_id": payload["from"],
                    "fee": str(fee),
                    "ts": payload["ts"]
                }
            )


class FeesModule(BankModule):
    name = "fees"

    def initialize(self, ctx: ModuleContext):
        service = FeeService(ctx)

        ctx.registry.register(FeesAPI, service)

        ctx.events.subscribe(
            "transfer.requested",
            service.on_transfer_requested
        )

        ctx.events.subscribe(
            "transfer.completed",
            service.on_transfer_completed
        )