from datetime import datetime
from decimal import Decimal
from dataclasses import FrozenInstanceError

import pytest

from bank.models.transaction import Transaction


def test_transaction_creation():
    operation_date = datetime(2026, 12, 15, 12, 0)

    transaction = Transaction(
        timestamp=operation_date,
        operation="deposit",
        amount=Decimal("1500.50"),
        balance_after=Decimal("2500.50"),
        description="Пополнение счета",
    )

    assert transaction.timestamp == operation_date
    assert transaction.operation == "deposit"
    assert transaction.amount == Decimal("1500.50")
    assert transaction.balance_after == Decimal("2500.50")
    assert transaction.status == "success"
    assert transaction.description == "Пополнение счета"


def test_transaction_immutability():
    transaction = Transaction(
        timestamp=datetime(2026, 12, 15),
        operation="withdrawal",
        amount=Decimal("500"),
        balance_after=Decimal("1000"),
    )

    with pytest.raises(FrozenInstanceError):
        transaction.amount = Decimal("200")


def test_transaction_amount_precision():
    transaction = Transaction(
        timestamp=datetime(2026, 12, 15),
        operation="deposit",
        amount=Decimal("0.10") + Decimal("0.20"),
        balance_after=Decimal("0.30"),
    )

    assert transaction.amount == Decimal("0.30")
    assert isinstance(transaction.amount, Decimal)