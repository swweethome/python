from unittest.mock import Mock

import pytest

from bankscope.analysis import Verdict
from bankscope.scenarios.authentication import (
    make_result,
    run
)


LOGIN = "test_user"
PASSWORD = "synthetic-password"
TOKEN = "synthetic-valid-token"


def response(status_code, data=None, error=None):
    return Mock(
        status_code=status_code,
        data=data,
        duration_ms=10.0,
        error=error
    )


def make_transport(
    valid_login_status=200,
    invalid_login_status=401,
    unauthorized_status=401,
    valid_token_status=200,
    token_missing=False
):
    transport = Mock()

    def request(service, method, path, **kwargs):
        if path == "/auth/login":
            payload = kwargs.get("json") or {}

            if (
                payload.get("login") == LOGIN
                and payload.get("password") == PASSWORD
            ):
                data = (
                    {}
                    if token_missing
                    else {"access_token": TOKEN}
                )

                return response(
                    valid_login_status,
                    data
                )

            return response(
                invalid_login_status,
                {"detail": "Invalid credentials"}
            )

        if kwargs.get("token") == TOKEN:
            return response(
                valid_token_status,
                {"login": LOGIN}
            )

        return response(
            unauthorized_status,
            {"detail": "Unauthorized"},
            error=(
                "Connection failed"
                if unauthorized_status is None
                else None
            )
        )

    transport.request.side_effect = request

    return transport


@pytest.mark.parametrize(
    "status, expected, verdict",
    [
        (200, {200}, Verdict.PASS),
        (401, {401}, Verdict.PASS),
        (403, {401, 403}, Verdict.PASS),
        (200, {401}, Verdict.FAIL),
        (500, {200}, Verdict.FAIL),
        (None, {200}, Verdict.ERROR)
    ]
)
def test_make_result(status, expected, verdict):
    result = make_result(
        "Test authentication",
        response(
            status,
            error=(
                "Connection failed"
                if status is None
                else None
            )
        ),
        expected
    )

    assert result.verdict == verdict
    assert result.module == "authentication"


def test_successful_authentication():
    results = run(
        make_transport(),
        LOGIN,
        PASSWORD
    )

    assert len(results) == 15

    assert all(
        result.verdict == Verdict.PASS
        for result in results
    )


def test_without_credentials():
    results = run(make_transport())

    assert any(
        result.verdict == Verdict.SKIP
        for result in results
    )


def test_invalid_credentials_accepted():
    results = run(
        make_transport(invalid_login_status=200),
        LOGIN,
        PASSWORD
    )

    assert any(
        result.verdict == Verdict.FAIL
        for result in results
    )


def test_unauthorized_access_allowed():
    results = run(
        make_transport(unauthorized_status=200),
        LOGIN,
        PASSWORD
    )

    assert any(
        result.verdict == Verdict.FAIL
        for result in results
    )


def test_valid_login_rejected():
    results = run(
        make_transport(valid_login_status=401),
        LOGIN,
        PASSWORD
    )

    assert any(
        result.verdict == Verdict.FAIL
        for result in results
    )


def test_valid_token_rejected():
    results = run(
        make_transport(valid_token_status=401),
        LOGIN,
        PASSWORD
    )

    assert any(
        result.verdict == Verdict.FAIL
        for result in results
    )


def test_missing_access_token():
    results = run(
        make_transport(token_missing=True),
        LOGIN,
        PASSWORD
    )

    assert any(
        result.verdict in (
            Verdict.FAIL,
            Verdict.ERROR
        )
        for result in results
    )


def test_network_error():
    results = run(
        make_transport(unauthorized_status=None),
        LOGIN,
        PASSWORD
    )

    assert any(
        result.verdict == Verdict.ERROR
        for result in results
    )


def test_all_protected_routes_checked():
    transport = make_transport()

    run(transport, LOGIN, PASSWORD)

    expected_routes = {
        ("task", "/auth/me"),
        ("task", "/tasks"),
        ("task", "/departments"),
        ("task", "/employees"),
        ("notification", "/notifications"),
        ("audit", "/audit")
    }

    actual_routes = {
        (call.args[0], call.args[2])
        for call in transport.request.call_args_list
        if call.args[1] == "GET"
    }

    assert expected_routes.issubset(actual_routes)


def test_valid_token_used():
    transport = make_transport()

    run(transport, LOGIN, PASSWORD)

    assert any(
        call.kwargs.get("token") == TOKEN
        for call in transport.request.call_args_list
    )


def test_results_do_not_contain_secrets():
    results = run(
        make_transport(),
        LOGIN,
        PASSWORD
    )

    for result in results:
        assert PASSWORD not in str(result)
        assert TOKEN not in str(result)


def test_result_module_name():
    results = run(
        make_transport(),
        LOGIN,
        PASSWORD
    )

    assert all(
        result.module == "authentication"
        for result in results
    )


import base64
import json
from unittest.mock import Mock, patch

import pytest

from bankscope.analysis import Verdict
from bankscope.scenarios.authentication import (
    get_token_expiration,
    check_expired_token,
)


def expiration_test_token(expiration):
    payload = json.dumps({
        "sub": "1",
        "iat": 990,
        "exp": expiration
    }).encode()

    encoded = base64.urlsafe_b64encode(
        payload
    ).decode().rstrip("=")

    return f"header.{encoded}.signature"


def expiration_response(status, data=None):
    return Mock(
        status_code=status,
        data=data,
        duration_ms=1.0,
        error=None
    )


def expiration_transport(
    expiration=1005,
    login_status=200,
    before_status=200,
    after_status=401
):
    transport = Mock()

    token = expiration_test_token(expiration)

    transport.request.side_effect = [
        expiration_response(
            login_status,
            {"access_token": token}
        ),
        expiration_response(before_status),
        *[
            expiration_response(after_status)
            for _ in range(6)
        ]
    ]

    return transport


@pytest.mark.parametrize(
    "expiration",
    [1005, 2000, 100000, 1234.5]
)
def test_get_token_expiration(expiration):
    token = expiration_test_token(expiration)

    assert get_token_expiration(token) == expiration


def test_get_token_expiration_invalid():
    with pytest.raises(Exception):
        get_token_expiration("invalid")


def test_expired_jwt_missing_credentials():
    transport = Mock()

    results = check_expired_token(transport)

    assert len(results) == 1
    assert results[0].verdict == Verdict.SKIP

    transport.request.assert_not_called()


def test_expired_jwt_login_failure():
    transport = expiration_transport(
        login_status=401
    )

    results = check_expired_token(
        transport, "admin", "test-password"
    )

    assert results[0].verdict == Verdict.FAIL


def test_expired_jwt_missing_token():
    transport = Mock()

    transport.request.return_value = (
        expiration_response(200, {})
    )

    results = check_expired_token(
        transport, "admin", "test-password"
    )

    assert results[0].verdict == Verdict.FAIL


def test_expired_jwt_already_expired():
    transport = expiration_transport(
        expiration=999
    )

    with patch(
        "bankscope.scenarios.authentication.time",
        return_value=1000
    ):
        results = check_expired_token(
            transport, "admin", "test-password"
        )

    assert results[0].verdict == Verdict.FAIL


def test_expired_jwt_wait_limit():
    transport = expiration_transport(
        expiration=2000
    )

    with patch(
        "bankscope.scenarios.authentication.time",
        return_value=1000
    ):
        results = check_expired_token(
            transport, "admin", "test-password",
            max_wait=30
        )

    assert results[0].verdict == Verdict.SKIP


def test_expired_jwt_success():
    transport = expiration_transport()

    with patch(
        "bankscope.scenarios.authentication.time",
        return_value=1000
    ), patch(
        "bankscope.scenarios.authentication.sleep"
    ) as mocked_sleep:

        results = check_expired_token(
            transport, "admin", "test-password"
        )

    assert len(results) == 7

    assert all(
        item.verdict == Verdict.PASS
        for item in results
    )

    mocked_sleep.assert_called_once_with(6)

    assert transport.request.call_count == 8


def test_expired_jwt_accepted():
    transport = expiration_transport(
        after_status=200
    )

    with patch(
        "bankscope.scenarios.authentication.time",
        return_value=1000
    ), patch(
        "bankscope.scenarios.authentication.sleep"
    ):
        results = check_expired_token(
            transport, "admin", "test-password"
        )

    assert results[0].verdict == Verdict.PASS

    assert all(
        item.verdict == Verdict.FAIL
        for item in results[1:]
    )


def test_expired_jwt_rejected_before_expiration():
    transport = expiration_transport(
        before_status=401
    )

    with patch(
        "bankscope.scenarios.authentication.time",
        return_value=1000
    ), patch(
        "bankscope.scenarios.authentication.sleep"
    ) as mocked_sleep:

        results = check_expired_token(
            transport, "admin", "test-password"
        )

    assert len(results) == 1
    assert results[0].verdict == Verdict.FAIL

    mocked_sleep.assert_not_called()


def test_expired_jwt_exception():
    transport = Mock()

    transport.request.side_effect = RuntimeError(
        "Test error"
    )

    results = check_expired_token(
        transport, "admin", "test-password"
    )

    assert results[0].verdict == Verdict.ERROR


def test_expired_jwt_invalid_payload():
    transport = Mock()

    transport.request.return_value = (
        expiration_response(
            200,
            {"access_token": "invalid"}
        )
    )

    results = check_expired_token(
        transport, "admin", "test-password"
    )

    assert results[0].verdict == Verdict.ERROR


def test_expired_jwt_same_token():
    transport = expiration_transport()

    with patch(
        "bankscope.scenarios.authentication.time",
        return_value=1000
    ), patch(
        "bankscope.scenarios.authentication.sleep"
    ):
        check_expired_token(
            transport, "admin", "test-password"
        )

    calls = transport.request.call_args_list[1:]

    tokens = [
        call.kwargs["token"]
        for call in calls
    ]

    assert len(tokens) == 7
    assert len(set(tokens)) == 1