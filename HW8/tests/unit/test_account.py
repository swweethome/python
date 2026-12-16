from datetime import datetime
from decimal import Decimal

import pytest

from bank.exceptions import (
    InvalidAmountError,
    InsufficientFundsError,
    AccountFrozenError,
    WithdrawalLimitError,
)
from bank.models.account import (
    DebitAccount,
    SavingsAccount,
    CreditAccount,
)


@pytest.mark.parametrize("amount", ["0", "-100", "abc", "NaN", "Infinity"])
def test_invalid_deposit(amount, clock):
    account = DebitAccount("d1", "client_01", clock=clock)

    with pytest.raises(InvalidAmountError, match="сумма"):
        account.deposit(amount)

    assert account.balance == Decimal("0")


@pytest.mark.parametrize("amount", ["0", "-10"])
def test_invalid_withdrawal(amount, funded_account):
    with pytest.raises(InvalidAmountError, match="сумма"):
        funded_account.withdraw(amount)

    assert funded_account.balance == Decimal("5000.00")


def test_deposit_and_withdrawal(clock):
    account = DebitAccount("d1", "client_01", clock=clock)

    account.deposit(Decimal("1500.50"))
    account.withdraw(Decimal("300.25"))

    assert account.balance == Decimal("1200.25")
    assert len(account.get_history()) == 2


@pytest.mark.parametrize(
    "amount, allowed",
    [
        ("5000.00", True),
        ("5000.01", False),
    ],
)
def test_debit_balance_boundary(funded_account, amount, allowed):
    if allowed:
        funded_account.withdraw(Decimal(amount))
        assert funded_account.balance == Decimal("0")
    else:
        with pytest.raises(
            InsufficientFundsError,
            match="Недостаточно средств",
        ):
            funded_account.withdraw(Decimal(amount))

        assert funded_account.balance == Decimal("5000.00")


@pytest.mark.parametrize(
    "amount, allowed",
    [
        ("20000.00", True),
        ("20000.01", False),
    ],
)
def test_credit_limit_boundary(clock, amount, allowed):
    account = CreditAccount(
        "cr1",
        "client_01",
        credit_limit="20000.00",
        clock=clock,
    )

    if allowed:
        account.withdraw(Decimal(amount))
        assert account.balance == Decimal("-20000.00")
    else:
        with pytest.raises(
            InsufficientFundsError,
            match="Недостаточно средств",
        ):
            account.withdraw(Decimal(amount))

        assert account.balance == Decimal("0")


def test_credit_debt_repayment(clock):
    account = CreditAccount(
        "cr1",
        "client_01",
        credit_limit="20000.00",
        clock=clock,
    )

    account.withdraw(Decimal("8000"))
    account.deposit(Decimal("3000"))

    assert account.balance == Decimal("-5000")


def test_savings_withdrawal_limit(clock):
    account = SavingsAccount(
        "s1",
        "client_01",
        clock=clock,
    )

    account.deposit(Decimal("10000"))

    for _ in range(3):
        account.withdraw(Decimal("1000"))

    with pytest.raises(WithdrawalLimitError, match="лимит"):
        account.withdraw(Decimal("1000"))

    assert account.balance == Decimal("7000")


def test_savings_limit_next_month(clock):
    account = SavingsAccount(
        "s1",
        "client_01",
        clock=clock,
    )

    account.deposit(Decimal("10000"))

    for _ in range(3):
        account.withdraw(Decimal("1000"))

    clock.set_time(datetime(2027, 1, 1))

    account.withdraw(Decimal("500"))

    assert account.balance == Decimal("6500")


@pytest.mark.parametrize(
    "account_class",
    [DebitAccount, SavingsAccount, CreditAccount],
)
@pytest.mark.parametrize("operation", ["deposit", "withdraw"])
def test_frozen_account(account_class, operation, clock):
    account = account_class(
        "frozen_01",
        "client_01",
        clock=clock,
    )

    account.deposit(Decimal("1000"))
    account.is_frozen = True

    with pytest.raises(AccountFrozenError, match="заблокирован"):
        getattr(account, operation)(Decimal("100"))

    assert account.balance == Decimal("1000")
    assert len(account.get_history()) == 1


def test_failed_operation_preserves_history(funded_account):
    history_before = funded_account.get_history()

    with pytest.raises(
        InsufficientFundsError,
        match="Недостаточно средств",
    ):
        funded_account.withdraw(Decimal("6000"))

    assert funded_account.get_history() == history_before
    assert funded_account.balance == Decimal("5000.00")