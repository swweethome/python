from decimal import Decimal

import pytest

from bank.external.currency_api import CurrencyAPI


def test_currency_api_is_abstract():
    with pytest.raises(TypeError, match="abstract"):
        CurrencyAPI()


def test_currency_api_stub(currency_api):
    currency_api.get_rate.side_effect = None
    currency_api.get_rate.return_value = Decimal("0.01")

    rate = currency_api.get_rate("RUB", "USD")

    assert rate == Decimal("0.01")
    assert isinstance(rate, Decimal)

    currency_api.get_rate.assert_called_once_with(
        "RUB", "USD"
    )