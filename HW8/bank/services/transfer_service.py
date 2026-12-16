from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

from bank.exceptions import (
    DailyLimitExceededError,
    InvalidAmountError,
    CurrencyServiceError,
)
from bank.models.account import validate_amount


class TransferService:
    def __init__(
        self,
        repository,
        currency_api,
        clock=None,
        daily_limit="100000.00",
    ):
        self.repository = repository
        self.currency_api = currency_api
        self.clock = clock or datetime.now
        self.daily_limit = validate_amount(daily_limit)
        self._daily_transfers = {}

    def _convert(self, amount, from_currency, to_currency):
        if from_currency == to_currency:
            return amount

        try:
            rate = Decimal(
                str(
                    self.currency_api.get_rate(
                        from_currency, to_currency
                    )
                )
            )
        except Exception as error:
            raise CurrencyServiceError(
                "Не удалось получить валютный курс"
            ) from error

        if not rate.is_finite() or rate <= 0:
            raise CurrencyServiceError(
                "Получен некорректный валютный курс"
            )

        return (amount * rate).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )

    def transfer(self, source_id, target_id, amount):
        amount = validate_amount(amount)

        if source_id == target_id:
            raise InvalidAmountError(
                "Перевод на тот же счёт запрещён"
            )

        with self.repository.lock:
            source = self.repository.get_account(source_id)
            target = self.repository.get_account(target_id)

            source._check_active()
            target._check_active()

            limit_key = (
                source.owner_id,
                self.clock().date(),
            )

            used_limit = self._daily_transfers.get(
                limit_key, Decimal("0.00")
            )

            amount_in_rub = self._convert(
                amount, source.currency, "RUB"
            )

            if used_limit + amount_in_rub > self.daily_limit:
                raise DailyLimitExceededError()

            target_amount = self._convert(
                amount, source.currency, target.currency
            )

            validate_amount(target_amount)

            source_state = source.snapshot()
            target_state = target.snapshot()

            try:
                source.withdraw(
                    amount,
                    description=f"Перевод на счёт {target_id}",
                )

                target.deposit(
                    target_amount,
                    description=f"Перевод со счёта {source_id}",
                )

            except Exception:
                source.restore(source_state)
                target.restore(target_state)
                raise

            self._daily_transfers[limit_key] = (
                used_limit + amount_in_rub
            )

            return target_amount