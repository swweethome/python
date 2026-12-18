from unittest.mock import Mock, patch

import pytest

from bankscope.analysis import Verdict
from bankscope.config import Config
from bankscope.scenarios.authorization import run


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
def environment():
    result = {}

    for index, label in enumerate(["A", "B", "C"], 1):
        result[label] = {
            "department": {
                "id": index
            },
            "employee": {
                "id": index * 10 + 1,
                "token": f"employee-{label}",
                "department_id": index,
                "role": "employee"
            },
            "manager": {
                "id": index * 10 + 2,
                "token": f"manager-{label}",
                "department_id": index,
                "role": "manager"
            }
        }

    return result


@pytest.fixture
def prepared_fixtures(environment):
    with patch(
        "bankscope.scenarios.authorization.Fixtures"
    ) as factory:

        fixtures = factory.return_value

        fixtures.create_environment.return_value = environment

        fixtures.create_task.return_value = {
            "id": 100,
            "author_id": 11,
            "to_department": 2,
            "status": "new"
        }

        yield fixtures


def make_transport(
    login_status=200,
    operation_status=403,
    outsider_tasks=None,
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

        if (
            method == "GET"
            and path == "/tasks"
            and kwargs.get("token") == "employee-C"
        ):
            return response(
                200,
                outsider_tasks
                if outsider_tasks is not None
                else []
            )

        return response(
            operation_status,
            {"id": 100}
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


def test_without_config():
    results = run(Mock(), LOGIN, PASSWORD)

    assert any(
        result.verdict == Verdict.SKIP
        for result in results
    )


def test_admin_login_failure(config):
    transport = make_transport(login_status=401)

    results = run(
        transport,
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


def test_environment_created(
    config,
    prepared_fixtures
):
    run(
        make_transport(),
        LOGIN,
        PASSWORD,
        config
    )

    prepared_fixtures.create_environment.assert_called_once()
    prepared_fixtures.create_task.assert_called()


def test_role_operations_checked(
    config,
    prepared_fixtures
):
    transport = make_transport()

    results = run(
        transport,
        LOGIN,
        PASSWORD,
        config
    )

    assert len(results) >= 15
    assert transport.request.call_count >= 15


def test_forbidden_operations_detected(
    config,
    prepared_fixtures
):
    results = run(
        make_transport(operation_status=200),
        LOGIN,
        PASSWORD,
        config
    )

    assert any(
        result.verdict == Verdict.FAIL
        for result in results
    )


def test_denied_operations(
    config,
    prepared_fixtures
):
    results = run(
        make_transport(operation_status=403),
        LOGIN,
        PASSWORD,
        config
    )

    assert any(
        result.verdict == Verdict.PASS
        for result in results
    )


def test_network_failure(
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


def test_outsider_task_list_requested(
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

    assert any(
        call.args[:3] == ("task", "GET", "/tasks")
        and call.kwargs.get("token") == "employee-C"
        for call in transport.request.call_args_list
    )


def test_outsider_data_leak(
    config,
    prepared_fixtures
):
    results = run(
        make_transport(
            operation_status=403,
            outsider_tasks=[{"id": 100}]
        ),
        LOGIN,
        PASSWORD,
        config
    )

    isolation_results = [
        result
        for result in results
        if result.verdict == Verdict.FAIL
    ]

    assert isolation_results


def test_data_leak_changes_result(
    config,
    prepared_fixtures
):
    safe_results = run(
        make_transport(outsider_tasks=[]),
        LOGIN,
        PASSWORD,
        config
    )

    unsafe_results = run(
        make_transport(
            outsider_tasks=[{"id": 100}]
        ),
        LOGIN,
        PASSWORD,
        config
    )

    safe_failures = sum(
        result.verdict == Verdict.FAIL
        for result in safe_results
    )

    unsafe_failures = sum(
        result.verdict == Verdict.FAIL
        for result in unsafe_results
    )

    assert unsafe_failures > safe_failures


def test_fixture_creation_error(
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


def test_result_module(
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
        result.module == "authorization"
        for result in results
    )