from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from bank.models.account import SavingsAccount


class InterestService:
    def __init__(self, repository, clock=None):
        self.repository = repository
        self.clock = clock or datetime.now

    def accrue_interest(self, account_id):
        with self.repository.lock:
            account = self.repository.get_account(account_id)

            if not isinstance(account, SavingsAccount):
                raise ValueError(
                    "Проценты начисляются только на накопительный счёт"
                )

            account._check_active()

            now = self.clock()
            current_month = (now.year, now.month)

            if account.last_interest_month == current_month:
                return Decimal("0.00")

            interest = (
                account.balance
                * account.interest_rate
                / Decimal("12")
            ).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP,
            )

            if interest > 0:
                account._balance += interest

                account._add_transaction(
                    "interest",
                    interest,
                    "Ежемесячное начисление процентов",
                )

            account.last_interest_month = current_month

            return interest