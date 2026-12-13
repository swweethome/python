from decimal import Decimal
from uuid import uuid4
from datetime import datetime, timezone

from core.module import BankModule, ModuleContext
from core.events import OperationRejected
from core.protocols import AccountsAPI, AuthAPI


class TransferService:
    def __init__(self, ctx):
        self.ctx = ctx

    def transfer(self, source, target, amount):
        amount = Decimal(str(amount))

        if not amount.is_finite() or amount <= 0:
            raise ValueError("Сумма должна быть положительной")

        if amount != amount.quantize(Decimal("0.01")):
            raise ValueError("Допустимо не более двух знаков после запятой")

        accounts = self.ctx.registry.get(AccountsAPI)
        auth = self.ctx.registry.get(AuthAPI)

        user = auth.current_user()

        sender = accounts.get_account(source)
        receiver = accounts.get_account(target)

        if sender["owner_id"] != user["user_id"]:
            raise PermissionError("Это не ваш счёт")

        payload = {
            "operation_id": uuid4().hex,
            "from": source,
            "to": target,
            "user_id": user["user_id"],
            "amount": str(amount),
            "currency": sender["currency"],
            "fee": "0.00",
            "transfer_type": (
                "internal"
                if sender["owner_id"] == receiver["owner_id"]
                else "external"
            ),
            "ts": datetime.now(timezone.utc).isoformat()
        }

        try:
            self.ctx.events.publish(
                "transfer.requested", payload
            )

            fee = Decimal(payload["fee"])

            accounts.transfer(
                source, target, amount, fee
            )

        except (OperationRejected, ValueError, PermissionError) as error:
            rejected = payload.copy()
            rejected["reason"] = str(error)

            self.ctx.events.publish(
                "transfer.rejected", rejected
            )

            raise

        self.ctx.events.publish(
            "transfer.completed", payload.copy()
        )

        return (
            f"Перевод выполнен: {amount} RUB. "
            f"Комиссия: {fee} RUB"
        )


class TransfersModule(BankModule):
    name = "transfers"

    def initialize(self, ctx: ModuleContext):
        service = TransferService(ctx)

        ctx.commands.register(
            "transfer",
            service.transfer,
            "transfer <source> <target> <amount>"
        )