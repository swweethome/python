from typing import Protocol
from decimal import Decimal


class Repository(Protocol):
    def save(self, collection: str, key: str, data: dict) -> None:
        ...

    def get(self, collection: str, key: str) -> dict | None:
        ...

    def list(self, collection: str) -> list[dict]:
        ...

    def delete(self, collection: str, key: str) -> None:
        ...


class AuthAPI(Protocol):
    def register(self, login: str, password: str) -> dict:
        ...

    def login(self, login: str, password: str) -> dict:
        ...

    def logout(self) -> None:
        ...

    def current_user(self) -> dict:
        ...


class AccountsAPI(Protocol):
    def open_account(self, account_type: str, currency: str) -> dict:
        ...

    def close_account(self, account_id: str) -> None:
        ...

    def get_account(self, account_id: str) -> dict:
        ...

    def list_accounts(self) -> list[dict]:
        ...

    def credit(self, account_id: str, amount: Decimal) -> None:
        ...

    def debit(self, account_id: str, amount: Decimal) -> None:
        ...

    def transfer(
        self,
        source: str,
        target: str,
        amount: Decimal,
        fee: Decimal
    ) -> None:
        ...


class FeesAPI(Protocol):
    def calculate(self, amount: Decimal) -> Decimal:
        ...