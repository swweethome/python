from threading import RLock

from bank.exceptions import AccountNotFoundError
from bank.models.customer import Customer
from bank.models.account import Account


class MemoryRepository:
    def __init__(self):
        self._customers: dict[str, Customer] = {}
        self._accounts: dict[str, Account] = {}
        self.lock = RLock()

    def add_customer(self, customer: Customer):
        if customer.customer_id in self._customers:
            raise ValueError("Клиент с таким ID уже существует")

        self._customers[customer.customer_id] = customer

    def get_customer(self, customer_id: str) -> Customer:
        if customer_id not in self._customers:
            raise KeyError(f"Клиент {customer_id} не найден")

        return self._customers[customer_id]

    def add_account(self, account: Account):
        if account.account_id in self._accounts:
            raise ValueError("Счёт с таким ID уже существует")

        customer = self.get_customer(account.owner_id)

        self._accounts[account.account_id] = account
        customer.account_ids.append(account.account_id)

    def get_account(self, account_id: str) -> Account:
        if account_id not in self._accounts:
            raise AccountNotFoundError(account_id)

        return self._accounts[account_id]

    def remove_account(self, account_id: str):
        account = self.get_account(account_id)
        customer = self.get_customer(account.owner_id)

        customer.account_ids.remove(account_id)
        del self._accounts[account_id]

    def get_customer_accounts(self, customer_id: str) -> list[Account]:
        customer = self.get_customer(customer_id)

        return [
            self.get_account(account_id)
            for account_id in customer.account_ids
        ]