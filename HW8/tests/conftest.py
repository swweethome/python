from datetime import datetime
from decimal import Decimal
from unittest.mock import Mock

import pytest

from bank.external.currency_api import CurrencyAPI
from bank.models.customer import Customer
from bank.repositories.memory_repo import MemoryRepository
from bank.services.account_service import AccountService


class FixedClock:
    def __init__(self, current_time):
        self.current_time = current_time

    def __call__(self):
        return self.current_time

    def set_time(self, new_time):
        self.current_time = new_time


@pytest.fixture(scope="module")
def base_date():
    return datetime(2026, 12, 15, 12, 0)


@pytest.fixture(scope="function")
def clock(base_date):
    return FixedClock(base_date)


@pytest.fixture(scope="function")
def repository():
    return MemoryRepository()


@pytest.fixture(scope="function")
def account_service(repository, clock):
    return AccountService(repository, clock=clock)


@pytest.fixture(scope="function")
def customer(repository):
    client = Customer(
        customer_id="client_01",
        full_name="Анна Петрова",
        email="anna@example.com",
    )

    repository.add_customer(client)

    return client


@pytest.fixture(scope="function")
def customer_accounts(customer, account_service):
    debit = account_service.open_account(
        "debit_01",
        customer.customer_id,
        account_type="debit",
    )

    savings = account_service.open_account(
        "savings_01",
        customer.customer_id,
        account_type="savings",
        interest_rate="0.12",
    )

    return customer, debit, savings


@pytest.fixture(scope="function")
def funded_account(customer_accounts):
    _, debit, _ = customer_accounts

    debit.deposit(Decimal("5000.00"))

    return debit


@pytest.fixture(scope="function")
def currency_api():
    api = Mock(spec=CurrencyAPI)

    rates = {
        ("RUB", "USD"): Decimal("0.01"),
        ("USD", "RUB"): Decimal("100.00"),
        ("RUB", "EUR"): Decimal("0.01"),
        ("EUR", "RUB"): Decimal("100.00"),
    }

    def get_test_rate(from_currency, to_currency):
        return rates[(from_currency, to_currency)]

    api.get_rate.side_effect = get_test_rate

    return api