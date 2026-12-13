import pytest
from decimal import Decimal

from core.protocols import AuthAPI, AccountsAPI, FeesAPI


@pytest.fixture
def bank_accounts(ctx):
    auth = ctx.registry.get(AuthAPI)
    auth.register("anna", "Test12345")
    auth.login("anna", "Test12345")

    accounts = ctx.registry.get(AccountsAPI)

    source = accounts.open_account("current")["account_id"]
    target = accounts.open_account("savings")["account_id"]

    accounts.credit(source, "10000")

    return accounts, source, target


def test_transfer(bank_accounts):
    accounts, source, target = bank_accounts

    accounts.transfer(source, target, "3000", "30")

    assert Decimal(
        accounts.get_account(source)["balance"]
    ) == Decimal("6970")

    assert Decimal(
        accounts.get_account(target)["balance"]
    ) == Decimal("3000")


def test_transfer_insufficient_funds(bank_accounts):
    accounts, source, target = bank_accounts

    with pytest.raises(ValueError):
        accounts.transfer(source, target, "10000", "100")


def test_transfer_same_account(bank_accounts):
    accounts, source, target = bank_accounts

    with pytest.raises(ValueError):
        accounts.transfer(source, source, "100", "10")


def test_transfer_negative_amount(bank_accounts):
    accounts, source, target = bank_accounts

    with pytest.raises(ValueError):
        accounts.transfer(source, target, "-100", "10")


def test_percentage_fee(ctx):
    fees = ctx.registry.get(FeesAPI)

    assert fees.calculate("3000") == Decimal("30.00")


def test_minimum_fee(ctx):
    fees = ctx.registry.get(FeesAPI)

    assert fees.calculate("100") == Decimal("10.00")