from abc import ABC, abstractmethod
from decimal import Decimal


class CurrencyAPI(ABC):

    @abstractmethod
    def get_rate(
        self,
        from_currency: str,
        to_currency: str,
    ) -> Decimal:
        pass