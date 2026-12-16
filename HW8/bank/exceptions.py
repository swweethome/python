class BankError(Exception):
    pass


class InsufficientFundsError(BankError):
    def __init__(self):
        super().__init__("Недостаточно средств на счёте")


class InvalidAmountError(BankError):
    def __init__(self, amount):
        super().__init__(f"Недопустимая сумма: {amount}")


class AccountFrozenError(BankError):
    def __init__(self, account_id):
        super().__init__(f"Счёт {account_id} заблокирован")


class AccountNotFoundError(BankError):
    def __init__(self, account_id):
        super().__init__(f"Счёт {account_id} не найден")


class DailyLimitExceededError(BankError):
    def __init__(self):
        super().__init__("Превышен суточный лимит переводов")


class WithdrawalLimitError(BankError):
    def __init__(self):
        super().__init__("Превышен месячный лимит снятий")


class CurrencyServiceError(BankError):
    def __init__(self, message="Ошибка сервиса валютных курсов"):
        super().__init__(message)