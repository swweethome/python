from datetime import date, datetime
from decimal import Decimal

import pytest

from bank.exceptions import (
    AccountNotFoundError,
    CurrencyServiceError,
)
from bank.services.report_service import ReportService


@pytest.fixture
def report_service(repository, currency_api):
    return ReportService(repository, currency_api)


def test_statement(customer_accounts, report_service, clock):
    _, debit, _ = customer_accounts

    debit.deposit(1000)

    clock.set_time(datetime(2026, 12, 16, 12, 0))
    debit.withdraw(200)

    clock.set_time(datetime(2026, 12, 17, 12, 0))
    debit.deposit(500)

    result = report_service.statement(
        debit.account_id,
        date(2026, 12, 15),
        date(2026, 12, 16),
    )

    assert len(result) == 2
    assert result[0].operation == "deposit"
    assert result[0].amount == Decimal("1000")
    assert result[1].operation == "withdrawal"
    assert result[1].amount == Decimal("200")


def test_statement_inclusive_boundaries(
    customer_accounts, report_service
):
    _, debit, _ = customer_accounts

    debit.deposit(1000)
    debit.withdraw(100)

    result = report_service.statement(
        debit.account_id,
        date(2026, 12, 15),
        date(2026, 12, 15),
    )

    assert len(result) == 2


def test_statement_without_transactions(
    customer_accounts, report_service
):
    _, debit, _ = customer_accounts

    result = report_service.statement(
        debit.account_id,
        date(2026, 12, 1),
        date(2026, 12, 31),
    )

    assert result == []


def test_statement_outside_period(
    funded_account, report_service
):
    result = report_service.statement(
        funded_account.account_id,
        date(2026, 11, 1),
        date(2026, 11, 30),
    )

    assert result == []


def test_statement_invalid_period(
    funded_account, report_service
):
    with pytest.raises(
        ValueError,
        match="Некорректный период выписки",
    ):
        report_service.statement(
            funded_account.account_id,
            date(2026, 12, 31),
            date(2026, 12, 1),
        )


def test_statement_missing_account(report_service):
    with pytest.raises(
        AccountNotFoundError,
        match="Счёт missing не найден",
    ):
        report_service.statement(
            "missing",
            date(2026, 12, 1),
            date(2026, 12, 31),
        )


def test_total_balance_same_currency(
    customer_accounts, report_service, currency_api
):
    customer, debit, savings = customer_accounts

    debit.deposit(5000)
    savings.deposit(10000)

    result = report_service.total_balance(
        customer.customer_id
    )

    assert result == Decimal("15000.00")

    currency_api.get_rate.assert_not_called()


def test_total_balance_different_currencies(
    customer_accounts,
    account_service,
    report_service,
    currency_api,
):
    customer, debit, _ = customer_accounts

    debit.deposit(5000)

    usd_account = account_service.open_account(
        "usd_01",
        customer.customer_id,
        currency="USD",
    )

    usd_account.deposit(100)

    result = report_service.total_balance(
        customer.customer_id, "RUB"
    )

    assert result == Decimal("15000.00")

    currency_api.get_rate.assert_called_once_with(
        "USD", "RUB"
    )


def test_total_balance_in_usd(
    customer_accounts, report_service
):
    customer, debit, savings = customer_accounts

    debit.deposit(5000)
    savings.deposit(10000)

    result = report_service.total_balance(
        customer.customer_id, "usd"
    )

    assert result == Decimal("150.00")


def test_total_balance_with_credit_debt(
    customer_accounts,
    account_service,
    report_service,
):
    customer, debit, savings = customer_accounts

    debit.deposit(15000)
    savings.deposit(10000)

    credit = account_service.open_account(
        "credit_01",
        customer.customer_id,
        account_type="credit",
    )

    credit.withdraw(5000)

    result = report_service.total_balance(
        customer.customer_id
    )

    assert result == Decimal("20000.00")


def test_total_balance_without_accounts(
    customer, report_service, currency_api
):
    result = report_service.total_balance(
        customer.customer_id
    )

    assert result == Decimal("0.00")

    currency_api.get_rate.assert_not_called()


def test_total_balance_missing_customer(report_service):
    with pytest.raises(
        KeyError,
        match="Клиент missing не найден",
    ):
        report_service.total_balance("missing")


def test_report_currency_service_error(
    customer_accounts,
    report_service,
    currency_api,
):
    customer, debit, _ = customer_accounts

    debit.deposit(5000)

    currency_api.get_rate.side_effect = CurrencyServiceError(
        "Валютный сервис недоступен"
    )

    with pytest.raises(
        CurrencyServiceError,
        match="Не удалось получить валютный курс",
    ):
        report_service.total_balance(
            customer.customer_id, "USD"
        )

    assert debit.balance == Decimal("5000")


@pytest.mark.parametrize("rate", ["0", "-1", "NaN"])
def test_report_invalid_currency_rate(
    customer_accounts,
    report_service,
    currency_api,
    rate,
):
    customer, debit, _ = customer_accounts

    debit.deposit(5000)

    currency_api.get_rate.side_effect = None
    currency_api.get_rate.return_value = Decimal(rate)

    with pytest.raises(
        CurrencyServiceError,
        match="Получен некорректный валютный курс",
    ):
        report_service.total_balance(
            customer.customer_id, "USD"
        )


def test_total_balance_rounding(
    customer_accounts,
    report_service,
    currency_api,
):
    customer, debit, _ = customer_accounts

    debit.deposit("123.45")

    currency_api.get_rate.side_effect = None
    currency_api.get_rate.return_value = Decimal("0.0123")

    result = report_service.total_balance(
        customer.customer_id, "USD"
    )

    assert result == Decimal("1.52")