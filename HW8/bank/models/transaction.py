from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class Transaction:
    timestamp: datetime
    operation: str
    amount: Decimal
    balance_after: Decimal
    status: str = "success"
    description: str = ""