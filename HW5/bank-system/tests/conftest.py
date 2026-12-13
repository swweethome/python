import pytest

from core.module import ModuleContext
from core.registry import Registry
from core.events import EventBus
from core.cli import CommandRegistry
from core.loader import ModuleLoader


@pytest.fixture
def ctx():
    context = ModuleContext(
        registry=Registry(),
        events=EventBus(),
        commands=CommandRegistry(),
        config={
            "persistence": {
                "backend": "memory"
            },
            "fees": {
                "rate": "0.01",
                "minimum": "10.00"
            },
            "limits": {
                "daily": "100000.00",
                "monthly": "500000.00"
            },
            "fraud_control": {
                "max_amount": "75000",
                "max_operations": 100,
                "window_seconds": 60
            }
        }
    )

    loader = ModuleLoader(context)

    loader.load([
        "persistence",
        "auth",
        "accounts",
        "limits",
        "fraud_control",
        "fees",
        "deposits",
        "withdrawals",
        "transfers",
        "reports"
    ])

    yield context

    loader.shutdown()