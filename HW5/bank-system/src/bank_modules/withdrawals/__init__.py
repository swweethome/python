from decimal import Decimal
from uuid import uuid4
from datetime import datetime, timezone

from core.module import BankModule, ModuleContext
from core.protocols import AccountsAPI, AuthAPI


class WithdrawalService:
    def __init__(self, ctx):
        self.ctx = ctx

    def withdraw(self, account_id, amount):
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

        if Decimal(account["balance"]) < amount:
            raise ValueError("Недостаточно средств")

        payload = {
            "operation_id": uuid4().hex,
            "account_id": account_id,
            "user_id": user["user_id"],
            "amount": str(amount),
            "currency": account["currency"],
            "ts": datetime.now(timezone.utc).isoformat()
        }

        self.ctx.events.publish(
            "withdrawal.requested", payload.copy()
        )

        accounts.debit(account_id, amount)

        self.ctx.events.publish(
            "money.withdrawn", payload.copy()
        )

        return f"Со счёта снято {amount} RUB"


class WithdrawalsModule(BankModule):
    name = "withdrawals"

    def initialize(self, ctx: ModuleContext):
        service = WithdrawalService(ctx)

        ctx.commands.register(
            "withdraw",
            service.withdraw,
            "withdraw <account_id> <amount>"
        )