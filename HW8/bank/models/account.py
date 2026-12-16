from datetime import datetime
from decimal import Decimal, InvalidOperation

from bank.exceptions import (
    InsufficientFundsError,
    InvalidAmountError,
    AccountFrozenError,
    WithdrawalLimitError,
)
from bank.models.transaction import Transaction


def validate_amount(amount) -> Decimal:
    try:
        value = Decimal(str(amount))
    except (InvalidOperation, ValueError, TypeError):
        raise InvalidAmountError(amount)

    if not value.is_finite():
        raise InvalidAmountError(amount)

    if value <= 0:
        raise InvalidAmountError(amount)

    if value.as_tuple().exponent < -2:
        raise InvalidAmountError(amount)

    return value


class Account:
    def __init__(
        self,
        account_id: str,
        owner_id: str,
        currency: str = "RUB",
        clock=None,
    ):
        self.account_id = account_id
        self.owner_id = owner_id
        self.currency = currency.upper()

        self._balance = Decimal("0.00")
        self._history = []
        self.is_frozen = False

        self._clock = clock or datetime.now

    @property
    def balance(self) -> Decimal:
        return self._balance

    def _check_active(self):
        if self.is_frozen:
            raise AccountFrozenError(self.account_id)

    def _add_transaction(self, operation, amount, description=""):
        transaction = Transaction(
            timestamp=self._clock(),
            operation=operation,
            amount=amount,
            balance_after=self._balance,
            description=description,
        )

        self._history.append(transaction)

    def deposit(self, amount, description=""):
        self._check_active()
        amount = validate_amount(amount)

        self._balance += amount

        self._add_transaction(
            "deposit", amount, description
        )

    def withdraw(self, amount, description=""):
        self._check_active()
        amount = validate_amount(amount)

        if amount > self._balance:
            raise InsufficientFundsError()

        self._balance -= amount

        self._add_transaction(
            "withdrawal", amount, description
        )

    def get_history(self):
        return tuple(self._history)

    def snapshot(self):
        return {
            "balance": self._balance,
            "history": self._history.copy(),
        }

    def restore(self, state):
        self._balance = state["balance"]
        self._history = state["history"].copy()


class DebitAccount(Account):
    pass


class SavingsAccount(Account):
    MAX_WITHDRAWALS = 3

    def __init__(
        self,
        account_id,
        owner_id,
        currency="RUB",
        clock=None,
        interest_rate="0.06",
    ):
        super().__init__(
            account_id, owner_id, currency, clock
        )

        self.interest_rate = Decimal(str(interest_rate))

        if (
            not self.interest_rate.is_finite()
            or not Decimal("0") <= self.interest_rate <= Decimal("1")
        ):
            raise ValueError("Некорректная процентная ставка")

        self._withdrawal_month = None
        self._withdrawal_count = 0
        self.last_interest_month = None

    def withdraw(self, amount, description=""):
        self._check_active()
        amount = validate_amount(amount)

        now = self._clock()
        current_month = (now.year, now.month)

        if self._withdrawal_month != current_month:
            count = 0
        else:
            count = self._withdrawal_count

        if count >= self.MAX_WITHDRAWALS:
            raise WithdrawalLimitError()

        super().withdraw(amount, description)

        self._withdrawal_month = current_month
        self._withdrawal_count = count + 1

    def snapshot(self):
        state = super().snapshot()

        state["withdrawal_month"] = self._withdrawal_month
        state["withdrawal_count"] = self._withdrawal_count
        state["last_interest_month"] = self.last_interest_month

        return state

    def restore(self, state):
        super().restore(state)

        self._withdrawal_month = state["withdrawal_month"]
        self._withdrawal_count = state["withdrawal_count"]
        self.last_interest_month = state["last_interest_month"]


class CreditAccount(Account):
    def __init__(
        self,
        account_id,
        owner_id,
        currency="RUB",
        clock=None,
        credit_limit="50000.00",
    ):
        super().__init__(
            account_id, owner_id, currency, clock
        )

        self.credit_limit = validate_amount(credit_limit)

    def withdraw(self, amount, description=""):
        self._check_active()
        amount = validate_amount(amount)

        available = self._balance + self.credit_limit

        if amount > available:
            raise InsufficientFundsError()

        self._balance -= amount

        self._add_transaction(
            "withdrawal", amount, description
        )