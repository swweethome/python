from unittest.mock import Mock, patch

import pytest

from bankscope.analysis import Verdict
from bankscope.config import Config
from bankscope.scenarios.access_policy import run


LOGIN = "admin"
PASSWORD = "synthetic-password"


def response(status_code, data=None, error=None):
    return Mock(
        status_code=status_code,
        data=data,
        duration_ms=10.0,
        error=error
    )


@pytest.fixture
def config():
    return Config(
        profile="full",
        confirm_disposable_db=True
    )


@pytest.fixture
def prepared_fixtures():
    with patch(
        "bankscope.scenarios.access_policy.Fixtures"
    ) as factory:

        fixtures = factory.return_value

        fixtures.create_environment.return_value = {
            "A": {
                "department": {"id": 1},
                "employee": {
                    "id": 11,
                    "token": "employee-token",
                    "is_active": True
                }
            }
        }

        yield fixtures


def make_transport(
    login_status=200,
    before_status=200,
    after_status=401,
    deactivate_status=200,
    is_active=False
):
    transport = Mock()
    deactivated = False

    def request(service, method, path, **kwargs):
        nonlocal deactivated

        if path == "/auth/login":
            return response(
                login_status,
                {"access_token": "admin-token"}
            )

        if (
            method == "PATCH"
            and path == "/employees/11/state"
        ):
            if deactivate_status == 200:
                deactivated = not is_active

            return response(
                deactivate_status,
                {
                    "id": 11,
                    "is_active": is_active
                }
            )

        if method == "GET":
            status = (
                after_status
                if deactivated
                else before_status
            )

            return response(
                status,
                [],
                error=(
                    "Connection failed"
                    if status is None
                    else None
                )
            )

        raise AssertionError(
            f"Unexpected request: {method} {path}"
        )

    transport.request.side_effect = request

    return transport


def test_safe_profile():
    transport = Mock()

    results = run(
        transport,
        LOGIN,
        PASSWORD,
        Config()
    )

    assert results
    assert all(
        result.verdict == Verdict.SKIP
        for result in results
    )

    transport.request.assert_not_called()


def test_login_failure(config):
    results = run(
        make_transport(login_status=401),
        LOGIN,
        PASSWORD,
        config
    )

    assert any(
        result.verdict in (
            Verdict.FAIL,
            Verdict.ERROR
        )
        for result in results
    )


@pytest.mark.parametrize("status", [401, 403])
def test_old_token_revoked(
    config,
    prepared_fixtures,
    status
):
    results = run(
        make_transport(after_status=status),
        LOGIN,
        PASSWORD,
        config
    )

    assert len(results) >= 7

    assert all(
        result.verdict == Verdict.PASS
        for result in results
    )


def test_old_token_still_valid(
    config,
    prepared_fixtures
):
    results = run(
        make_transport(after_status=200),
        LOGIN,
        PASSWORD,
        config
    )

    assert sum(
        result.verdict == Verdict.POLICY_FAIL
        for result in results
    ) == 3


def test_unexpected_server_error(
    config,
    prepared_fixtures
):
    results = run(
        make_transport(after_status=500),
        LOGIN,
        PASSWORD,
        config
    )

    assert any(
        result.verdict == Verdict.ERROR
        for result in results
    )

    assert not any(
        result.verdict == Verdict.POLICY_FAIL
        for result in results
    )


def test_network_error(
    config,
    prepared_fixtures
):
    results = run(
        make_transport(after_status=None),
        LOGIN,
        PASSWORD,
        config
    )

    assert any(
        result.verdict == Verdict.ERROR
        for result in results
    )


def test_deactivation_failure(
    config,
    prepared_fixtures
):
    results = run(
        make_transport(deactivate_status=403),
        LOGIN,
        PASSWORD,
        config
    )

    assert any(
        result.verdict in (
            Verdict.FAIL,
            Verdict.ERROR
        )
        for result in results
    )


def test_employee_remains_active(
    config,
    prepared_fixtures
):
    results = run(
        make_transport(is_active=True),
        LOGIN,
        PASSWORD,
        config
    )

    assert any(
        result.verdict in (
            Verdict.FAIL,
            Verdict.ERROR
        )
        for result in results
    )


def test_deactivation_request(
    config,
    prepared_fixtures
):
    transport = make_transport()

    run(
        transport,
        LOGIN,
        PASSWORD,
        config
    )

    calls = [
        call
        for call in transport.request.call_args_list
        if call.args[:3] == (
            "task",
            "PATCH",
            "/employees/11/state"
        )
    ]

    assert len(calls) == 1

    assert calls[0].kwargs["json"] == {
        "is_active": False
    }

    assert calls[0].kwargs["token"] == "admin-token"


def test_same_token_used_before_and_after(
    config,
    prepared_fixtures
):
    transport = make_transport()

    run(
        transport,
        LOGIN,
        PASSWORD,
        config
    )

    expected_routes = {
        ("task", "/auth/me"),
        ("task", "/tasks"),
        ("notification", "/notifications")
    }

    for service, path in expected_routes:
        calls = [
            call
            for call in transport.request.call_args_list
            if call.args[:3] == (
                service, "GET", path
            )
        ]

        assert len(calls) == 2

        assert all(
            call.kwargs.get("token")
            == "employee-token"
            for call in calls
        )


def test_fixture_error(
    config,
    prepared_fixtures
):
    prepared_fixtures.create_environment.side_effect = (
        RuntimeError("Synthetic fixture error")
    )

    results = run(
        make_transport(),
        LOGIN,
        PASSWORD,
        config
    )

    assert any(
        result.verdict == Verdict.ERROR
        for result in results
    )


def test_module_name(
    config,
    prepared_fixtures
):
    results = run(
        make_transport(),
        LOGIN,
        PASSWORD,
        config
    )

    assert all(
        result.module == "access_policy"
        for result in results
    )