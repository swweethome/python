from datetime import datetime
from decimal import Decimal
from unittest.mock import patch

import pytest

from bank.exceptions import (
    InsufficientFundsError,
    InvalidAmountError,
    AccountFrozenError,
    AccountNotFoundError,
    DailyLimitExceededError,
    CurrencyServiceError,
)
from bank.models.customer import Customer
from bank.services.transfer_service import TransferService


@pytest.fixture
def transfer_service(repository, currency_api, clock):
    return TransferService(
        repository,
        currency_api,
        clock=clock,
        daily_limit="1000.00",
    )


def test_same_currency_transfer(
    customer_accounts, transfer_service, currency_api
):
    _, source, target = customer_accounts
    source.deposit(2000)

    result = transfer_service.transfer(
        source.account_id, target.account_id, 750
    )

    assert result == Decimal("750")
    assert source.balance == Decimal("1250")
    assert target.balance == Decimal("750")

    currency_api.get_rate.assert_not_called()


def test_currency_conversion(
    customer_accounts, account_service,
    transfer_service, currency_api
):
    customer, source, _ = customer_accounts
    source.deposit(2000)

    target = account_service.open_account(
        "usd_01", customer.customer_id, currency="USD"
    )

    result = transfer_service.transfer(
        source.account_id, target.account_id, 800
    )

    assert result == Decimal("8.00")
    assert source.balance == Decimal("1200")
    assert target.balance == Decimal("8.00")

    currency_api.get_rate.assert_called_once_with(
        "RUB", "USD"
    )


@pytest.mark.parametrize("amount", [0, -50, "abc"])
def test_invalid_transfer_amount(
    customer_accounts, transfer_service, amount
):
    _, source, target = customer_accounts

    with pytest.raises(InvalidAmountError, match="сумма"):
        transfer_service.transfer(
            source.account_id, target.account_id, amount
        )


def test_insufficient_funds(
    customer_accounts, transfer_service
):
    _, source, target = customer_accounts
    source.deposit(100)

    with pytest.raises(
        InsufficientFundsError,
        match="Недостаточно средств",
    ):
        transfer_service.transfer(
            source.account_id, target.account_id, 200
        )

    assert source.balance == Decimal("100")
    assert target.balance == Decimal("0")


@pytest.mark.parametrize("frozen_side", ["source", "target"])
def test_frozen_account_transfer(
    customer_accounts, transfer_service, frozen_side
):
    _, source, target = customer_accounts
    source.deposit(500)

    if frozen_side == "source":
        source.is_frozen = True
    else:
        target.is_frozen = True

    with pytest.raises(
        AccountFrozenError, match="заблокирован"
    ):
        transfer_service.transfer(
            source.account_id, target.account_id, 100
        )

    assert source.balance == Decimal("500")
    assert target.balance == Decimal("0")


def test_daily_limit(
    customer_accounts, transfer_service
):
    _, source, target = customer_accounts
    source.deposit(3000)

    transfer_service.transfer(
        source.account_id, target.account_id, 1000
    )

    with pytest.raises(
        DailyLimitExceededError, match="суточный лимит"
    ):
        transfer_service.transfer(
            source.account_id, target.account_id, "0.01"
        )

    assert source.balance == Decimal("2000")
    assert target.balance == Decimal("1000")


def test_daily_limit_reset(
    customer_accounts, transfer_service, clock
):
    _, source, target = customer_accounts
    source.deposit(3000)

    transfer_service.transfer(
        source.account_id, target.account_id, 1000
    )

    clock.set_time(datetime(2026, 12, 16))

    transfer_service.transfer(
        source.account_id, target.account_id, 1000
    )

    assert source.balance == Decimal("1000")
    assert target.balance == Decimal("2000")


def test_atomicity_rollback(
    customer_accounts, transfer_service
):
    _, source, target = customer_accounts
    source.deposit(2000)

    source_before = source.snapshot()
    target_before = target.snapshot()

    with patch.object(
        target,
        "deposit",
        side_effect=RuntimeError("Ошибка зачисления"),
    ):
        with pytest.raises(
            RuntimeError, match="Ошибка зачисления"
        ):
            transfer_service.transfer(
                source.account_id,
                target.account_id,
                1000,
            )

    assert source.snapshot() == source_before
    assert target.snapshot() == target_before

    transfer_service.transfer(
        source.account_id, target.account_id, 1000
    )

    assert source.balance == Decimal("1000")
    assert target.balance == Decimal("1000")


def test_savings_rollback(
    customer_accounts, transfer_service
):
    _, target, source = customer_accounts
    source.deposit(2000)

    state_before = source.snapshot()

    with patch.object(
        target,
        "deposit",
        side_effect=RuntimeError("Сбой"),
    ):
        with pytest.raises(RuntimeError, match="Сбой"):
            transfer_service.transfer(
                source.account_id,
                target.account_id,
                100,
            )

    assert source.snapshot() == state_before
    assert target.balance == Decimal("0")


def test_currency_service_unavailable(
    customer_accounts, account_service,
    transfer_service, currency_api
):
    customer, source, _ = customer_accounts
    source.deposit(1000)

    target = account_service.open_account(
        "usd_01", customer.customer_id, currency="USD"
    )

    currency_api.get_rate.side_effect = TimeoutError(
        "Service unavailable"
    )

    with pytest.raises(
        CurrencyServiceError,
        match="Не удалось получить валютный курс",
    ):
        transfer_service.transfer(
            source.account_id, target.account_id, 500
        )

    assert source.balance == Decimal("1000")
    assert target.balance == Decimal("0")


@pytest.mark.parametrize("rate", ["0", "-1", "NaN"])
def test_invalid_currency_rate(
    customer_accounts, account_service,
    transfer_service, currency_api, rate
):
    customer, source, _ = customer_accounts
    source.deposit(1000)

    target = account_service.open_account(
        "usd_01", customer.customer_id, currency="USD"
    )

    currency_api.get_rate.side_effect = None
    currency_api.get_rate.return_value = Decimal(rate)

    with pytest.raises(
        CurrencyServiceError,
        match="некорректный валютный курс",
    ):
        transfer_service.transfer(
            source.account_id, target.account_id, 100
        )

    assert source.balance == Decimal("1000")
    assert target.balance == Decimal("0")


def test_self_transfer(
    funded_account, transfer_service
):
    with pytest.raises(
        InvalidAmountError, match="тот же счёт"
    ):
        transfer_service.transfer(
            funded_account.account_id,
            funded_account.account_id,
            100,
        )


def test_missing_target(
    funded_account, transfer_service
):
    with pytest.raises(
        AccountNotFoundError,
        match="Счёт missing не найден",
    ):
        transfer_service.transfer(
            funded_account.account_id, "missing", 100
        )


def test_shared_customer_limit(
    customer_accounts, account_service, transfer_service
):
    customer, first, second = customer_accounts

    third = account_service.open_account(
        "third_01", customer.customer_id
    )

    first.deposit(1000)
    second.deposit(1000)

    transfer_service.transfer(
        first.account_id, third.account_id, 700
    )

    with pytest.raises(
        DailyLimitExceededError, match="суточный лимит"
    ):
        transfer_service.transfer(
            second.account_id, third.account_id, 301
        )


def test_independent_customer_limits(
    repository, customer_accounts,
    account_service, transfer_service
):
    _, source, target = customer_accounts
    source.deposit(2000)

    repository.add_customer(
        Customer(
            "client_02",
            "Иван Смирнов",
            "ivan@example.com",
        )
    )

    second_source = account_service.open_account(
        "second_01", "client_02"
    )

    second_source.deposit(2000)

    transfer_service.transfer(
        source.account_id, target.account_id, 1000
    )

    transfer_service.transfer(
        second_source.account_id, target.account_id, 1000
    )

    assert target.balance == Decimal("2000")