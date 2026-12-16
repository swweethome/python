from datetime import datetime
from decimal import Decimal

import pytest

from bank.exceptions import (
    AccountFrozenError,
    AccountNotFoundError,
)
from bank.services.interest_service import InterestService


@pytest.fixture
def interest_service(repository, clock):
    return InterestService(repository, clock=clock)


def test_monthly_interest(customer_accounts, interest_service):
    _, _, savings = customer_accounts

    savings.deposit(10000)

    result = interest_service.accrue_interest(
        savings.account_id
    )

    assert result == Decimal("100.00")
    assert savings.balance == Decimal("10100.00")
    assert savings.last_interest_month == (2026, 12)


def test_no_duplicate_interest(
    customer_accounts, interest_service
):
    _, _, savings = customer_accounts

    savings.deposit(10000)

    interest_service.accrue_interest(savings.account_id)

    result = interest_service.accrue_interest(
        savings.account_id
    )

    assert result == Decimal("0.00")
    assert savings.balance == Decimal("10100.00")
    assert len(savings.get_history()) == 2


def test_interest_next_month(
    customer_accounts, interest_service, clock
):
    _, _, savings = customer_accounts

    savings.deposit(10000)

    interest_service.accrue_interest(savings.account_id)

    clock.set_time(datetime(2027, 1, 15, 12, 0))

    result = interest_service.accrue_interest(
        savings.account_id
    )

    assert result == Decimal("101.00")
    assert savings.balance == Decimal("10201.00")
    assert savings.last_interest_month == (2027, 1)


def test_interest_transaction(
    customer_accounts, interest_service, clock
):
    _, _, savings = customer_accounts

    savings.deposit(10000)

    interest_service.accrue_interest(savings.account_id)

    transaction = savings.get_history()[-1]

    assert transaction.operation == "interest"
    assert transaction.amount == Decimal("100.00")
    assert transaction.balance_after == Decimal("10100.00")
    assert transaction.timestamp == clock()
    assert transaction.status == "success"
    assert transaction.description == (
        "Ежемесячное начисление процентов"
    )


def test_interest_empty_account(
    customer_accounts, interest_service
):
    _, _, savings = customer_accounts

    result = interest_service.accrue_interest(
        savings.account_id
    )

    assert result == Decimal("0.00")
    assert savings.balance == Decimal("0.00")
    assert len(savings.get_history()) == 0


@pytest.mark.parametrize(
    "balance, expected_interest",
    [
        ("1000.00", "10.00"),
        ("1234.56", "12.35"),
        ("0.01", "0.00"),
        ("0.50", "0.01"),
    ],
)
def test_interest_rounding(
    customer_accounts,
    interest_service,
    balance,
    expected_interest,
):
    _, _, savings = customer_accounts

    savings.deposit(balance)

    result = interest_service.accrue_interest(
        savings.account_id
    )

    assert result == Decimal(expected_interest)
    assert savings.balance == (
        Decimal(balance) + Decimal(expected_interest)
    )


def test_zero_interest_rate(
    customer, account_service, interest_service
):
    savings = account_service.open_account(
        "zero_rate",
        customer.customer_id,
        account_type="savings",
        interest_rate="0",
    )

    savings.deposit(10000)

    result = interest_service.accrue_interest(
        savings.account_id
    )

    assert result == Decimal("0.00")
    assert savings.balance == Decimal("10000.00")


@pytest.mark.parametrize("account_type", ["debit", "credit"])
def test_interest_wrong_account_type(
    customer,
    account_service,
    interest_service,
    account_type,
):
    account = account_service.open_account(
        "wrong_type",
        customer.customer_id,
        account_type=account_type,
    )

    with pytest.raises(
        ValueError,
        match="Проценты начисляются только на накопительный счёт",
    ):
        interest_service.accrue_interest(account.account_id)


def test_interest_frozen_account(
    customer_accounts, interest_service
):
    _, _, savings = customer_accounts

    savings.deposit(10000)
    savings.is_frozen = True

    with pytest.raises(
        AccountFrozenError,
        match="заблокирован",
    ):
        interest_service.accrue_interest(savings.account_id)

    assert savings.balance == Decimal("10000.00")
    assert savings.last_interest_month is None


def test_interest_missing_account(interest_service):
    with pytest.raises(
        AccountNotFoundError,
        match="Счёт missing не найден",
    ):
        interest_service.accrue_interest("missing")