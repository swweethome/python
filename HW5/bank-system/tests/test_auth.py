import pytest

from core.protocols import AuthAPI


def test_registration(ctx):
    auth = ctx.registry.get(AuthAPI)
    user = auth.register("anna", "Test12345")

    assert user["login"] == "anna"
    assert user["role"] == "client"


def test_duplicate_registration(ctx):
    auth = ctx.registry.get(AuthAPI)
    auth.register("anna", "Test12345")

    with pytest.raises(ValueError):
        auth.register("anna", "Test12345")


def test_short_password(ctx):
    auth = ctx.registry.get(AuthAPI)

    with pytest.raises(ValueError):
        auth.register("anna", "123")


def test_login(ctx):
    auth = ctx.registry.get(AuthAPI)
    auth.register("anna", "Test12345")
    user = auth.login("anna", "Test12345")

    assert user["login"] == "anna"


def test_wrong_password(ctx):
    auth = ctx.registry.get(AuthAPI)
    auth.register("anna", "Test12345")

    with pytest.raises(ValueError):
        auth.login("anna", "WrongPassword")


def test_logout(ctx):
    auth = ctx.registry.get(AuthAPI)
    auth.register("anna", "Test12345")
    auth.login("anna", "Test12345")
    auth.logout()

    with pytest.raises(PermissionError):
        auth.current_user()