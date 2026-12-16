from datetime import date, datetime
from decimal import Decimal

import pytest

from bank.models.customer import Customer
from bank.services.transfer_service import TransferService
from bank.services.interest_service import InterestService
from bank.services.report_service import ReportService


@pytest.mark.integration
def test_complete_bank_workflow(
    repository,
    account_service,
    currency_api,
    clock,
):
    transfer_service = TransferService(
        repository, currency_api, clock=clock
    )

    interest_service = InterestService(
        repository, clock=clock
    )

    report_service = ReportService(
        repository, currency_api
    )

    first_customer = Customer(
        "client_01",
        "Анна Петрова",
        "anna@example.com",
    )

    second_customer = Customer(
        "client_02",
        "Иван Смирнов",
        "ivan@example.com",
    )

    repository.add_customer(first_customer)
    repository.add_customer(second_customer)

    debit = account_service.open_account(
        "debit_01",
        first_customer.customer_id,
        account_type="debit",
        currency="RUB",
    )

    savings = account_service.open_account(
        "savings_01",
        first_customer.customer_id,
        account_type="savings",
        currency="RUB",
        interest_rate="0.12",
    )

    credit = account_service.open_account(
        "credit_01",
        second_customer.customer_id,
        account_type="credit",
        currency="USD",
        credit_limit="1000.00",
    )

    debit.deposit(50000)
    savings.deposit(10000)
    credit.withdraw(100)

    assert debit.balance == Decimal("50000")
    assert savings.balance == Decimal("10000")
    assert credit.balance == Decimal("-100")

    transfer_service.transfer(
        debit.account_id,
        savings.account_id,
        10000,
    )

    assert debit.balance == Decimal("40000")
    assert savings.balance == Decimal("20000")

    transfer_service.transfer(
        debit.account_id,
        credit.account_id,
        15000,
    )

    assert debit.balance == Decimal("25000")
    assert credit.balance == Decimal("50.00")

    currency_api.get_rate.assert_called_once_with(
        "RUB", "USD"
    )

    clock.set_time(datetime(2027, 1, 15, 12, 0))

    interest = interest_service.accrue_interest(
        savings.account_id
    )

    assert interest == Decimal("200.00")
    assert savings.balance == Decimal("20200.00")

    statement = report_service.statement(
        debit.account_id,
        date(2026, 12, 1),
        date(2026, 12, 31),
    )

    assert len(statement) == 3

    assert [item.operation for item in statement] == [
        "deposit",
        "withdrawal",
        "withdrawal",
    ]

    first_total = report_service.total_balance(
        first_customer.customer_id, "RUB"
    )

    second_total = report_service.total_balance(
        second_customer.customer_id, "RUB"
    )

    assert first_total == Decimal("45200.00")
    assert second_total == Decimal("5000.00")