from decimal import Decimal
from uuid import uuid4
from datetime import datetime, timezone

from core.module import BankModule, ModuleContext
from core.protocols import AccountsAPI, AuthAPI


class DepositService:
    def __init__(self, ctx):
        self.ctx = ctx

    def deposit(self, account_id, amount):
        amount = Decimal(str(amount))

        if not amount.is_finite() or amount <= 0:
            raise ValueError("Сумма должна быть положительной")

        if amount != amount.quantize(Decimal("0.01")):
            raise ValueError("Допустимо не более двух знаков после запятой")

        accounts = self.ctx.registry.get(AccountsAPI)
        auth = self.ctx.registry.get(AuthAPI)

        user = auth.current_user()
        account = accounts.get_account(account_id)

        if account["owner_id"] != user["user_id"]:
            raise PermissionError("Это не ваш счёт")

        payload = {
            "operation_id": uuid4().hex,
            "account_id": account_id,
            "user_id": user["user_id"],
            "amount": str(amount),
            "currency": account["currency"],
            "ts": datetime.now(timezone.utc).isoformat()
        }

        self.ctx.events.publish(
            "deposit.requested", payload.copy()
        )

        accounts.credit(account_id, amount)

        self.ctx.events.publish(
            "money.deposited", payload.copy()
        )

        return f"Счёт пополнен на {amount} RUB"


class DepositsModule(BankModule):
    name = "deposits"

    def initialize(self, ctx: ModuleContext):
        service = DepositService(ctx)

        ctx.commands.register(
            "deposit",
            service.deposit,
            "deposit <account_id> <amount>"
        )