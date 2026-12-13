import pytest
import subprocess
from pathlib import Path

from core.protocols import AuthAPI, AccountsAPI


def test_account_access_isolation(ctx):
    auth = ctx.registry.get(AuthAPI)
    accounts = ctx.registry.get(AccountsAPI)

    auth.register("anna", "Test12345")
    auth.register("maria", "Test12345")

    auth.login("anna", "Test12345")
    account_id = accounts.open_account()["account_id"]

    auth.logout()
    auth.login("maria", "Test12345")

    with pytest.raises(PermissionError):
        accounts.balance(account_id)


def test_accounts_list_isolation(ctx):
    auth = ctx.registry.get(AuthAPI)
    accounts = ctx.registry.get(AccountsAPI)

    auth.register("anna", "Test12345")
    auth.register("maria", "Test12345")

    auth.login("anna", "Test12345")
    accounts.open_account()

    auth.logout()
    auth.login("maria", "Test12345")

    assert accounts.list_accounts() == []


def test_unauthorized_account_creation(ctx):
    accounts = ctx.registry.get(AccountsAPI)

    with pytest.raises(PermissionError):
        accounts.open_account()


def test_architecture_contracts():
    root = Path(__file__).resolve().parents[1]

    result = subprocess.run(
        ["lint-imports"],
        cwd=root,
        capture_output=True,
        text=True
    )

    assert result.returncode == 0, result.stdout + result.stderr