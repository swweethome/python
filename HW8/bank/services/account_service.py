from bank.models.account import (
    DebitAccount,
    SavingsAccount,
    CreditAccount,
)


class AccountService:
    def __init__(self, repository, clock=None):
        self.repository = repository
        self.clock = clock

    def open_account(
        self,
        account_id,
        owner_id,
        account_type="debit",
        currency="RUB",
        **kwargs,
    ):
        self.repository.get_customer(owner_id)

        account_types = {
            "debit": DebitAccount,
            "savings": SavingsAccount,
            "credit": CreditAccount,
        }

        if account_type not in account_types:
            raise ValueError("Неизвестный тип счёта")

        account_class = account_types[account_type]

        account = account_class(
            account_id=account_id,
            owner_id=owner_id,
            currency=currency,
            clock=self.clock,
            **kwargs,
        )

        self.repository.add_account(account)

        return account

    def close_account(self, account_id):
        account = self.repository.get_account(account_id)

        if account.balance != 0:
            raise ValueError(
                "Нельзя закрыть счёт с ненулевым балансом"
            )

        self.repository.remove_account(account_id)

    def freeze_account(self, account_id):
        account = self.repository.get_account(account_id)
        account.is_frozen = True

    def unfreeze_account(self, account_id):
        account = self.repository.get_account(account_id)
        account.is_frozen = False