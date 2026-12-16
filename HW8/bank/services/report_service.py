from decimal import Decimal, ROUND_HALF_UP

from bank.exceptions import CurrencyServiceError


class ReportService:
    def __init__(self, repository, currency_api):
        self.repository = repository
        self.currency_api = currency_api

    def statement(self, account_id, start_date, end_date):
        if start_date > end_date:
            raise ValueError("Некорректный период выписки")

        account = self.repository.get_account(account_id)

        return [
            transaction
            for transaction in account.get_history()
            if start_date <= transaction.timestamp.date() <= end_date
        ]

    def total_balance(self, customer_id, currency="RUB"):
        currency = currency.upper()

        accounts = self.repository.get_customer_accounts(
            customer_id
        )

        total = Decimal("0.00")

        for account in accounts:
            if account.currency == currency:
                total += account.balance
            else:
                try:
                    rate = Decimal(
                        str(
                            self.currency_api.get_rate(
                                account.currency,
                                currency,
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

                total += account.balance * rate

        return total.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )