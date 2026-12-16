from decimal import Decimal

import pytest

from bank.exceptions import (
    AccountFrozenError,
    AccountNotFoundError,
)
from bank.models.account import (
    DebitAccount,
    SavingsAccount,
    CreditAccount,
)


@pytest.mark.parametrize(
    "account_type, expected_class",
    [
        ("debit", DebitAccount),
        ("savings", SavingsAccount),
        ("credit", CreditAccount),
    ],
)
def test_open_account(
    account_service, repository, customer,
    account_type, expected_class
):
    account = account_service.open_account(
        "a1", customer.customer_id, account_type
    )

    assert isinstance(account, expected_class)
    assert account.balance == Decimal("0")
    assert repository.get_account("a1") is account
    assert "a1" in customer.account_ids


def test_open_account_unknown_customer(account_service):
    with pytest.raises(KeyError, match="Клиент missing не найден"):
        account_service.open_account("a1", "missing")


def test_unknown_account_type(account_service, customer):
    with pytest.raises(ValueError, match="Неизвестный тип счёта"):
        account_service.open_account(
            "a1", customer.customer_id, "unknown"
        )


def test_freeze_account(account_service, customer):
    account = account_service.open_account(
        "a1", customer.customer_id
    )

    account_service.freeze_account("a1")

    assert account.is_frozen is True

    with pytest.raises(AccountFrozenError):
        account.deposit(100)


def test_unfreeze_account(account_service, customer):
    account = account_service.open_account(
        "a1", customer.customer_id
    )

    account_service.freeze_account("a1")
    account_service.unfreeze_account("a1")

    assert account.is_frozen is False

    account.deposit(100)

    assert account.balance == Decimal("100")


def test_close_empty_account(
    account_service, repository, customer
):
    account_service.open_account(
        "a1", customer.customer_id
    )

    account_service.close_account("a1")

    assert "a1" not in customer.account_ids

    with pytest.raises(
        AccountNotFoundError,
        match="Счёт a1 не найден"
    ):
        repository.get_account("a1")


def test_close_nonzero_account(account_service, customer):
    account = account_service.open_account(
        "a1", customer.customer_id
    )

    account.deposit(500)

    with pytest.raises(
        ValueError,
        match="Нельзя закрыть счёт с ненулевым балансом"
    ):
        account_service.close_account("a1")

    assert account.balance == Decimal("500")
    assert "a1" in customer.account_ids