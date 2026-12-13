from decimal import Decimal

from core.module import BankModule, ModuleContext
from core.protocols import Repository, AuthAPI


class BonusService:
    def __init__(self, ctx):
        self.ctx = ctx

        config = ctx.config.get("bonus_points", {})

        self.rate = Decimal(
            str(config.get("rate", "0.01"))
        )

    @property
    def repository(self):
        return self.ctx.registry.get(Repository)

    def accrue(self, payload):
        operation_id = payload["operation_id"]

        if self.repository.get("bonus_operations", operation_id):
            return

        user_id = payload["user_id"]

        amount = Decimal(payload["amount"])

        points = (amount * self.rate).quantize(
            Decimal("0.01")
        )

        self.repository.save(
            "bonus_operations",
            operation_id,
            {
                "user_id": user_id,
                "points": str(points),
                "reversed": False
            }
        )

        print(f"[BONUS] Начислено бонусов: {points}")

    def reverse(self, payload):
        operation_id = payload["operation_id"]

        record = self.repository.get(
            "bonus_operations",
            operation_id
        )

        if record is not None:
            record["reversed"] = True

            self.repository.save(
                "bonus_operations",
                operation_id,
                record
            )

    def balance(self):
        auth = self.ctx.registry.get(AuthAPI)
        user = auth.current_user()

        total = sum(
            (
                Decimal(record["points"])
                for record in self.repository.list("bonus_operations")
                if record["user_id"] == user["user_id"]
                and not record["reversed"]
            ),
            Decimal("0")
        )

        return f"Бонусный баланс: {total}"


class BonusPointsModule(BankModule):
    name = "bonus_points"

    def initialize(self, ctx: ModuleContext):
        service = BonusService(ctx)

        ctx.events.subscribe(
            "money.deposited",
            service.accrue
        )

        ctx.events.subscribe(
            "transfer.completed",
            service.accrue
        )

        ctx.events.subscribe(
            "operation.reversed",
            service.reverse
        )

        ctx.commands.register(
            "bonuses",
            service.balance,
            "bonuses — показать бонусный баланс"
        )