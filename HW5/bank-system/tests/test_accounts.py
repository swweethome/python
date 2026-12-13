import pytest
from decimal import Decimal

from core.protocols import AuthAPI, AccountsAPI


@pytest.fixture
def accounts(ctx):
    auth = ctx.registry.get(AuthAPI)
    auth.register("anna", "Test12345")
    auth.login("anna", "Test12345")

    return ctx.registry.get(AccountsAPI)


def test_open_current_account(accounts):
    account = accounts.open_account("current", "RUB")

    assert account["type"] == "current"
    assert Decimal(account["balance"]) == 0
    assert account["closed"] is False


def test_open_savings_account(accounts):
    account = accounts.open_account("savings", "RUB")

    assert account["type"] == "savings"


def test_invalid_account_type(accounts):
    with pytest.raises(ValueError):
        accounts.open_account("invalid", "RUB")


def test_invalid_currency(accounts):
    with pytest.raises(ValueError):
        accounts.open_account("current", "USD")


def test_deposit(accounts):
    account = accounts.open_account()
    account_id = account["account_id"]

    accounts.credit(account_id, "1000")

    assert Decimal(
        accounts.get_account(account_id)["balance"]
    ) == Decimal("1000")


def test_withdrawal(accounts):
    account_id = accounts.open_account()["account_id"]

    accounts.credit(account_id, "1000")
    accounts.debit(account_id, "300")

    assert Decimal(
        accounts.get_account(account_id)["balance"]
    ) == Decimal("700")


def test_insufficient_funds(accounts):
    account_id = accounts.open_account()["account_id"]

    with pytest.raises(ValueError):
        accounts.debit(account_id, "1000")


def test_negative_amount(accounts):
    account_id = accounts.open_account()["account_id"]

    with pytest.raises(ValueError):
        accounts.credit(account_id, "-100")


def test_close_empty_account(accounts):
    account_id = accounts.open_account()["account_id"]

    accounts.close_account(account_id)

    with pytest.raises(ValueError):
        accounts.get_account(account_id)


def test_close_nonempty_account(accounts):
    account_id = accounts.open_account()["account_id"]
    accounts.credit(account_id, "100")

    with pytest.raises(ValueError):
        accounts.close_account(account_id)