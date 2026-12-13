from decimal import Decimal
from uuid import uuid4

from core.module import BankModule, ModuleContext
from core.protocols import Repository, AuthAPI, AccountsAPI


class AccountsService:
    def __init__(self, ctx):
        self.ctx = ctx

    @property
    def repository(self):
        return self.ctx.registry.get(Repository)

    @property
    def auth(self):
        return self.ctx.registry.get(AuthAPI)

    def open_account(self, account_type="current", currency="RUB"):
        user = self.auth.current_user()

        if account_type not in ("current", "savings"):
            raise ValueError("Недопустимый тип счёта")

        if currency != "RUB":
            raise ValueError("Поддерживается только RUB")

        account = {
            "account_id": uuid4().hex[:12],
            "owner_id": user["user_id"],
            "type": account_type,
            "currency": currency,
            "balance": "0.00",
            "closed": False
        }

        self.save(account)

        self.ctx.events.publish(
            "account.opened", account.copy()
        )

        return account

    def save(self, account):
        self.repository.save(
            "accounts",
            account["account_id"],
            account
        )

    def get_account(self, account_id):
        account = self.repository.get(
            "accounts", account_id
        )

        if account is None:
            raise ValueError("Счёт не найден")

        if account["closed"]:
            raise ValueError("Счёт закрыт")

        return account

    def owned_account(self, account_id):
        user = self.auth.current_user()
        account = self.get_account(account_id)

        if account["owner_id"] != user["user_id"]:
            raise PermissionError("Это не ваш счёт")

        return account

    def list_accounts(self):
        user = self.auth.current_user()

        return [
            account
            for account in self.repository.list("accounts")
            if account["owner_id"] == user["user_id"]
        ]

    def close_account(self, account_id):
        account = self.owned_account(account_id)

        if Decimal(account["balance"]) != 0:
            raise ValueError("Баланс счёта должен быть нулевым")

        account["closed"] = True
        self.save(account)

        self.ctx.events.publish(
            "account.closed",
            {"account_id": account_id}
        )

        return "Счёт закрыт"

    def validate_amount(self, amount):
        amount = Decimal(str(amount))

        if not amount.is_finite() or amount <= 0:
            raise ValueError("Сумма должна быть положительной")

        if amount != amount.quantize(Decimal("0.01")):
            raise ValueError("Допустимо не более двух знаков после запятой")

        return amount

    def credit(self, account_id, amount):
        amount = self.validate_amount(amount)
        account = self.get_account(account_id)

        account["balance"] = str(
            Decimal(account["balance"]) + amount
        )

        self.save(account)

    def debit(self, account_id, amount):
        amount = self.validate_amount(amount)
        account = self.owned_account(account_id)

        balance = Decimal(account["balance"])

        if balance < amount:
            raise ValueError("Недостаточно средств")

        account["balance"] = str(balance - amount)

        self.save(account)

    def transfer(self, source, target, amount, fee):
        amount = self.validate_amount(amount)
        fee = Decimal(str(fee))

        if not fee.is_finite() or fee < 0:
            raise ValueError("Некорректная комиссия")

        if fee != fee.quantize(Decimal("0.01")):
            raise ValueError("Некорректная точность комиссии")

        if source == target:
            raise ValueError("Нельзя перевести деньги на тот же счёт")

        sender = self.owned_account(source)
        receiver = self.get_account(target)

        if sender["currency"] != receiver["currency"]:
            raise ValueError("Валюты счетов не совпадают")

        total = amount + fee

        if Decimal(sender["balance"]) < total:
            raise ValueError("Недостаточно средств с учётом комиссии")

        sender["balance"] = str(
            Decimal(sender["balance"]) - total
        )

        receiver["balance"] = str(
            Decimal(receiver["balance"]) + amount
        )

        self.save(sender)
        self.save(receiver)

    def reverse_operation(self, payload):
        operation = payload["operation"]
        event = operation["event"]
        amount = Decimal(operation["amount"])

        if event == "money.deposited":
            account = self.get_account(operation["account_id"])
            balance = Decimal(account["balance"])

            if balance < amount:
                raise ValueError(
                    "Недостаточно средств для отмены пополнения"
                )

            account["balance"] = str(balance - amount)
            self.save(account)

        elif event == "money.withdrawn":
            account = self.get_account(operation["account_id"])

            account["balance"] = str(
                Decimal(account["balance"]) + amount
            )

            self.save(account)

        elif event == "transfer.completed":
            sender = self.get_account(operation["from"])
            receiver = self.get_account(operation["to"])
            fee = Decimal(operation.get("fee", "0"))

            if Decimal(receiver["balance"]) < amount:
                raise ValueError(
                    "Недостаточно средств для отмены перевода"
                )

            sender["balance"] = str(
                Decimal(sender["balance"]) + amount + fee
            )

            receiver["balance"] = str(
                Decimal(receiver["balance"]) - amount
            )

            self.save(sender)
            self.save(receiver)

        else:
            raise ValueError("Неподдерживаемый тип операции")

    def balance(self, account_id):
        account = self.owned_account(account_id)

        return (
            f'{account["balance"]} '
            f'{account["currency"]}'
        )


class AccountsModule(BankModule):
    name = "accounts"

    def initialize(self, ctx: ModuleContext):
        service = AccountsService(ctx)

        ctx.registry.register(AccountsAPI, service)

        ctx.events.subscribe(
            "operation.reversal_requested",
            service.reverse_operation
        )

        ctx.commands.register(
            "open_account",
            service.open_account,
            "open_account <current/savings> <RUB>"
        )

        ctx.commands.register(
            "close_account",
            service.close_account,
            "close_account <account_id>"
        )

        ctx.commands.register(
            "accounts",
            service.list_accounts,
            "Список своих счетов"
        )

        ctx.commands.register(
            "balance",
            service.balance,
            "balance <account_id>"
        )