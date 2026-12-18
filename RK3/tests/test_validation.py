from unittest.mock import Mock, patch

import pytest

from bankscope.analysis import Verdict
from bankscope.config import Config
from bankscope.scenarios.validation import run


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
        "bankscope.scenarios.validation.Fixtures"
    ) as factory:

        fixtures = factory.return_value

        fixtures.create_environment.return_value = {
            "A": {
                "department": {"id": 1},
                "employee": {
                    "id": 11,
                    "token": "author-token"
                }
            },
            "B": {
                "department": {"id": 2}
            }
        }

        yield fixtures


def is_valid_payload(payload):
    if not isinstance(payload, dict):
        return False

    title = payload.get("title")
    description = payload.get("description")
    department = payload.get("to_department")
    assignee = payload.get("assignee")
    priority = payload.get("priority", "medium")
    deadline = payload.get("deadline")

    allowed_fields = {
        "title",
        "description",
        "to_department",
        "assignee",
        "priority",
        "deadline"
    }

    return (
        isinstance(title, str)
        and 1 <= len(title) <= 200
        and isinstance(description, str)
        and 1 <= len(description) <= 10000
        and isinstance(department, int)
        and department > 0
        and (
            assignee is None
            or (
                isinstance(assignee, int)
                and assignee > 0
            )
        )
        and priority in {
            "low",
            "medium",
            "high",
            "critical"
        }
        and deadline != "invalid"
        and set(payload).issubset(allowed_fields)
    )


def make_transport(
    login_status=200,
    valid_status=201,
    invalid_status=422,
    malformed_status=422,
    network_error=False
):
    transport = Mock()

    def request(service, method, path, **kwargs):
        if path == "/auth/login":
            return response(
                login_status,
                {"access_token": "admin-token"}
            )

        if network_error:
            return response(
                None,
                error="Connection failed"
            )

        if path == "/tasks" and method == "POST":

            if kwargs.get("content") is not None:
                return response(
                    malformed_status,
                    {"detail": "Malformed JSON"}
                )

            payload = kwargs.get("json")

            if is_valid_payload(payload):
                return response(
                    valid_status,
                    {"id": 100}
                )

            return response(
                invalid_status,
                {"detail": "Validation error"}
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


def test_successful_validation(
    config,
    prepared_fixtures
):
    results = run(
        make_transport(),
        LOGIN,
        PASSWORD,
        config
    )

    assert len(results) >= 27

    assert all(
        result.verdict == Verdict.PASS
        for result in results
    )


def test_invalid_payloads_accepted(
    config,
    prepared_fixtures
):
    results = run(
        make_transport(invalid_status=201),
        LOGIN,
        PASSWORD,
        config
    )

    assert sum(
        result.verdict == Verdict.FAIL
        for result in results
    ) >= 13


def test_valid_payloads_rejected(
    config,
    prepared_fixtures
):
    results = run(
        make_transport(valid_status=422),
        LOGIN,
        PASSWORD,
        config
    )

    assert sum(
        result.verdict == Verdict.FAIL
        for result in results
    ) >= 9


def test_malformed_json_accepted(
    config,
    prepared_fixtures
):
    results = run(
        make_transport(malformed_status=201),
        LOGIN,
        PASSWORD,
        config
    )

    assert sum(
        result.verdict == Verdict.FAIL
        for result in results
    ) >= 5


def test_server_error(
    config,
    prepared_fixtures
):
    results = run(
        make_transport(
            valid_status=500,
            invalid_status=500,
            malformed_status=500
        ),
        LOGIN,
        PASSWORD,
        config
    )

    assert results

    assert all(
        result.verdict == Verdict.FAIL
        for result in results
    )


def test_network_error(
    config,
    prepared_fixtures
):
    results = run(
        make_transport(network_error=True),
        LOGIN,
        PASSWORD,
        config
    )

    assert any(
        result.verdict == Verdict.ERROR
        for result in results
    )


def test_all_payload_groups_sent(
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
            "task", "POST", "/tasks"
        )
    ]

    valid = [
        call
        for call in calls
        if is_valid_payload(call.kwargs.get("json"))
    ]

    invalid = [
        call
        for call in calls
        if call.kwargs.get("json") is not None
        and not is_valid_payload(
            call.kwargs["json"]
        )
    ]

    malformed = [
        call
        for call in calls
        if call.kwargs.get("content") is not None
    ]

    assert len(valid) == 9
    assert len(invalid) == 13
    assert len(malformed) == 5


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
        result.module == "validation"
        for result in results
    )