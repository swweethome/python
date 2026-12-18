from itertools import count
from unittest.mock import Mock, patch

import pytest

from bankscope.analysis import Verdict
from bankscope.config import Config
from bankscope.scenarios.business_logic import run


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
        "bankscope.scenarios.business_logic.Fixtures"
    ) as factory:

        fixtures = factory.return_value

        fixtures.create_environment.return_value = {
            "A": {
                "department": {"id": 1},
                "employee": {
                    "id": 11,
                    "token": "author-token"
                },
                "manager": {
                    "id": 12,
                    "token": "manager-a-token"
                }
            },
            "B": {
                "department": {"id": 2},
                "employee": {
                    "id": 21,
                    "token": "executor-token"
                },
                "manager": {
                    "id": 22,
                    "token": "manager-b-token"
                }
            },
            "C": {
                "department": {"id": 3},
                "employee": {
                    "id": 31,
                    "token": "outsider-token"
                },
                "manager": {
                    "id": 32,
                    "token": "manager-c-token"
                }
            }
        }

        task_ids = count(100)

        def create_task(token, department_id):
            return {
                "id": next(task_ids),
                "status": "new",
                "to_department": department_id,
                "assignee": None
            }

        fixtures.create_task.side_effect = create_task

        yield fixtures


def make_transport(
    login_status=200,
    operation_status=200,
    wrong_status=False,
    wrong_department=False,
    allow_forbidden=False,
    allow_empty_rejection=False,
    transfer_status=200,
    invalid_body=False,
    raise_on_status=False
):
    transport = Mock()
    tasks = {}

    transitions = {
        "new": {"in_progress"},
        "in_progress": {"on_review", "rejected"},
        "on_review": {"done", "rejected"},
        "done": set(),
        "rejected": set()
    }

    def request(service, method, path, **kwargs):

        if path == "/auth/login":
            return response(
                login_status,
                {"access_token": "admin-token"}
            )

        if operation_status is None:
            return response(
                None,
                error="Connection failed"
            )

        if operation_status != 200:
            return response(operation_status)

        payload = kwargs.get("json") or {}
        token = kwargs.get("token")

        if path.endswith("/status"):

            if raise_on_status:
                raise RuntimeError(
                    "Synthetic request error"
                )

            task_id = int(path.split("/")[2])

            task = tasks.setdefault(
                task_id,
                {
                    "id": task_id,
                    "status": "new",
                    "to_department": 2,
                    "assignee": None
                }
            )

            old_status = task["status"]
            new_status = payload.get("status")
            comment = payload.get("comment")

            if not allow_forbidden:

                if new_status not in transitions[old_status]:
                    return response(409)

                if (
                    new_status == "done"
                    and token != "author-token"
                ):
                    return response(403)

                if (
                    new_status == "rejected"
                    and not allow_empty_rejection
                    and (
                        not comment
                        or not comment.strip()
                    )
                ):
                    return response(422)

            task["status"] = new_status

            if new_status == "in_progress":
                task["assignee"] = 21

            if invalid_body:
                return response(200, None)

            result = task.copy()

            if wrong_status:
                result["status"] = "unknown"

            return response(200, result)

        if path.endswith("/transfer"):

            if transfer_status != 200:
                return response(transfer_status)

            task_id = int(path.split("/")[2])

            task = {
                "id": task_id,
                "status": "new",
                "to_department": (
                    999
                    if wrong_department
                    else payload.get("to_department")
                ),
                "assignee": None
            }

            tasks[task_id] = task

            return response(200, task.copy())

        raise AssertionError(
            f"Unexpected request: {method} {path}"
        )

    transport.request.side_effect = request

    return transport


def execute(transport, config):
    return run(
        transport,
        LOGIN,
        PASSWORD,
        config
    )


def by_name(results):
    return {
        result.name: result
        for result in results
    }


def test_safe_profile():
    transport = Mock()

    results = execute(
        transport,
        Config()
    )

    assert len(results) == 1
    assert results[0].verdict == Verdict.SKIP

    transport.request.assert_not_called()


def test_without_config():
    transport = Mock()

    results = run(transport)

    assert len(results) == 1
    assert results[0].verdict == Verdict.SKIP

    transport.request.assert_not_called()


def test_login_failure(config):
    results = execute(
        make_transport(login_status=401),
        config
    )

    assert len(results) == 1
    assert results[0].verdict == Verdict.ERROR


def test_business_scenarios_executed(
    config,
    prepared_fixtures
):
    transport = make_transport()

    results = execute(transport, config)

    assert len(results) == 18

    assert all(
        result.verdict == Verdict.PASS
        for result in results
    )

    prepared_fixtures.create_environment.assert_called_once()

    assert prepared_fixtures.create_task.call_count == 12

    paths = [
        call.args[2]
        for call in transport.request.call_args_list
    ]

    assert any(
        path.endswith("/status")
        for path in paths
    )

    assert any(
        path.endswith("/transfer")
        for path in paths
    )


def test_required_statuses_checked(
    config,
    prepared_fixtures
):
    transport = make_transport()

    execute(transport, config)

    statuses = {
        call.kwargs.get("json", {}).get("status")
        for call in transport.request.call_args_list
        if call.args[2].endswith("/status")
    }

    assert {
        "in_progress",
        "on_review",
        "done",
        "rejected"
    }.issubset(statuses)


def test_forbidden_transitions_detected(
    config,
    prepared_fixtures
):
    results = by_name(
        execute(
            make_transport(allow_forbidden=True),
            config
        )
    )

    forbidden_checks = [
        "Forbidden new to done",
        "Forbidden in_progress to done",
        "Executor cannot close task",
        "Done is terminal",
        "Reject without comment",
        "Rejected is terminal"
    ]

    for name in forbidden_checks:
        assert results[name].verdict == Verdict.FAIL


def test_wrong_status_detected(
    config,
    prepared_fixtures
):
    correct_results = execute(
        make_transport(),
        config
    )

    assert all(
        result.verdict == Verdict.PASS
        for result in correct_results
    )

    incorrect_results = by_name(
        execute(
            make_transport(wrong_status=True),
            config
        )
    )

    assert incorrect_results[
        "Allowed new to in_progress: resulting status"
    ].verdict == Verdict.FAIL

    assert incorrect_results[
        "Allowed in_progress to on_review"
    ].verdict == Verdict.SKIP

    assert incorrect_results[
        "Transfer task to another department"
    ].verdict == Verdict.PASS


def test_wrong_department_detected(
    config,
    prepared_fixtures
):
    results = by_name(
        execute(
            make_transport(wrong_department=True),
            config
        )
    )

    assert results[
        "Transfer task to another department"
    ].verdict == Verdict.PASS

    assert results[
        "Transfer resets task state"
    ].verdict == Verdict.FAIL


def test_rejection_comments_checked(
    config,
    prepared_fixtures
):
    transport = make_transport()

    execute(transport, config)

    rejection_payloads = [
        call.kwargs["json"]
        for call in transport.request.call_args_list
        if call.args[2].endswith("/status")
        and call.kwargs.get("json", {}).get("status")
        == "rejected"
    ]

    assert rejection_payloads

    assert any(
        not payload.get("comment")
        for payload in rejection_payloads
    )

    assert any(
        payload.get("comment")
        for payload in rejection_payloads
    )


def test_network_error(
    config,
    prepared_fixtures
):
    results = execute(
        make_transport(operation_status=None),
        config
    )

    assert any(
        result.verdict == Verdict.ERROR
        for result in results
    )


def test_fixture_error(
    config,
    prepared_fixtures
):
    prepared_fixtures.create_environment.side_effect = (
        RuntimeError("Synthetic fixture error")
    )

    results = execute(
        make_transport(),
        config
    )

    assert len(results) == 1
    assert results[0].verdict == Verdict.ERROR


def test_module_name(
    config,
    prepared_fixtures
):
    results = execute(
        make_transport(),
        config
    )

    assert all(
        result.module == "business_logic"
        for result in results
    )


def test_mutant_two_detected(
    config,
    prepared_fixtures
):
    results = execute(
        make_transport(
            allow_empty_rejection=True
        ),
        config
    )

    failures = [
        result
        for result in results
        if result.verdict == Verdict.FAIL
    ]

    assert len(failures) == 1

    assert failures[0].name == (
        "Reject without comment"
    )

    assert len(results) == 18

    assert sum(
        result.verdict == Verdict.PASS
        for result in results
    ) == 17


def test_mutant_two_does_not_interrupt_scenario(
    config,
    prepared_fixtures
):
    results = by_name(
        execute(
            make_transport(
                allow_empty_rejection=True
            ),
            config
        )
    )

    assert results[
        "Reject without comment"
    ].verdict == Verdict.FAIL

    assert results[
        "Reject with comment"
    ].verdict == Verdict.PASS

    assert results[
        "Reject with comment: resulting status"
    ].verdict == Verdict.PASS

    assert results[
        "Rejected is terminal"
    ].verdict == Verdict.PASS

    assert results[
        "Transfer resets task state"
    ].verdict == Verdict.PASS

    assert not any(
        result.verdict in (
            Verdict.ERROR,
            Verdict.SKIP
        )
        for result in results.values()
    )


def test_rejection_tasks_are_independent(
    config,
    prepared_fixtures
):
    transport = make_transport()

    execute(transport, config)

    without_comment = set()
    with_comment = set()

    for call in transport.request.call_args_list:

        if not call.args[2].endswith("/status"):
            continue

        payload = call.kwargs.get("json", {})

        if payload.get("status") != "rejected":
            continue

        task_id = call.args[2].split("/")[2]

        if payload.get("comment"):
            with_comment.add(task_id)
        else:
            without_comment.add(task_id)

    assert without_comment
    assert with_comment

    assert without_comment.isdisjoint(
        with_comment
    )


def test_failed_transition_does_not_stop_module(
    config,
    prepared_fixtures
):
    results = by_name(
        execute(
            make_transport(operation_status=500),
            config
        )
    )

    assert results[
        "Allowed new to in_progress"
    ].verdict == Verdict.FAIL

    assert results[
        "Allowed new to in_progress: resulting status"
    ].verdict == Verdict.SKIP

    assert results[
        "Transfer task to another department"
    ].verdict == Verdict.FAIL

    assert results[
        "Transfer resets task state"
    ].verdict == Verdict.SKIP


def test_failed_transfer(
    config,
    prepared_fixtures
):
    results = by_name(
        execute(
            make_transport(transfer_status=409),
            config
        )
    )

    assert results[
        "Transfer task to another department"
    ].verdict == Verdict.FAIL

    assert results[
        "Transfer resets task state"
    ].verdict == Verdict.SKIP


def test_invalid_response_body(
    config,
    prepared_fixtures
):
    results = by_name(
        execute(
            make_transport(invalid_body=True),
            config
        )
    )

    assert results[
        "Allowed new to in_progress: resulting status"
    ].verdict == Verdict.FAIL

    assert results[
        "Transfer resets task state"
    ].verdict == Verdict.PASS


def test_status_exception_does_not_stop_transfer(
    config,
    prepared_fixtures
):
    results = by_name(
        execute(
            make_transport(raise_on_status=True),
            config
        )
    )

    assert results[
        "Allowed new to in_progress"
    ].verdict == Verdict.ERROR

    assert results[
        "Transfer task to another department"
    ].verdict == Verdict.PASS

    assert results[
        "Transfer resets task state"
    ].verdict == Verdict.PASS


def test_task_creation_exception(
    config,
    prepared_fixtures
):
    prepared_fixtures.create_task.side_effect = (
        RuntimeError("Synthetic task creation error")
    )

    results = execute(
        make_transport(),
        config
    )

    assert results

    assert all(
        result.verdict == Verdict.ERROR
        for result in results
    )

    assert any(
        result.name == "Transfer task to another department"
        for result in results
    )