from threading import Lock
from unittest.mock import Mock, patch

import pytest

from bankscope.analysis import Verdict
from bankscope.config import Config
from bankscope.scenarios import concurrency as race
from bankscope.scenarios.concurrency import (
    ROUNDS,
    WORKERS,
    valid_race_result,
    get_status_events,
    valid_audit_event,
    poll_audit_events,
    run
)


def test_rounds_count():
    assert ROUNDS >= 20


def test_workers_count():
    assert 5 <= WORKERS <= 10


def test_valid_race_result():
    assert valid_race_result(
        [200, 409, 409, 409, 409]
    )


def test_valid_race_different_order():
    assert valid_race_result(
        [409, 409, 200, 409, 409]
    )


def test_valid_race_different_client_errors():
    assert valid_race_result(
        [200, 400, 403, 404, 409]
    )


def test_two_successful_requests():
    assert not valid_race_result(
        [200, 200, 409, 409, 409]
    )


def test_three_successful_requests():
    assert not valid_race_result(
        [200, 200, 200, 409, 409]
    )


def test_all_successful_requests():
    assert not valid_race_result(
        [200, 200, 200, 200, 200]
    )


def test_no_successful_requests():
    assert not valid_race_result(
        [409, 409, 409, 409, 409]
    )


@pytest.mark.parametrize(
    "error_code",
    [500, 501, 502, 503, 504]
)
def test_server_error(error_code):
    assert not valid_race_result(
        [200, 409, 409, 409, error_code]
    )


@pytest.mark.parametrize(
    "redirect_code",
    [301, 302, 307, 308]
)
def test_redirect_response(redirect_code):
    assert not valid_race_result(
        [200, 409, 409, 409, redirect_code]
    )


def test_empty_results():
    assert not valid_race_result([])


def test_insufficient_results():
    assert not valid_race_result(
        [200, 409, 409]
    )


def test_excess_results():
    assert not valid_race_result(
        [200, 409, 409, 409, 409, 409]
    )


def test_client_error_lower_boundary():
    assert valid_race_result(
        [200, 400, 400, 400, 400]
    )


def test_client_error_upper_boundary():
    assert valid_race_result(
        [200, 499, 499, 499, 499]
    )


def test_preserves_input():
    codes = [409, 200, 409, 409, 409]
    original = codes.copy()

    valid_race_result(codes)

    assert codes == original


@pytest.mark.parametrize(
    "profile, confirmation",
    [
        ("safe", False),
        ("safe", True),
        ("full", False)
    ]
)
def test_concurrency_without_confirmation(
    profile,
    confirmation
):
    transport = Mock()

    config = Config(
        profile=profile,
        confirm_disposable_db=confirmation
    )

    results = run(
        transport,
        config=config
    )

    assert len(results) == 1
    assert results[0].verdict == Verdict.SKIP

    transport.request.assert_not_called()


def test_concurrency_without_config():
    transport = Mock()

    results = run(transport)

    assert len(results) == 1
    assert results[0].verdict == Verdict.SKIP

    transport.request.assert_not_called()


def test_concurrency_network_error():
    transport = Mock()

    transport.request.side_effect = RuntimeError(
        "Synthetic network error"
    )

    results = run(
        transport,
        login="test_user",
        password="synthetic_password",
        config=race_config()
    )

    assert len(results) == 1
    assert results[0].verdict == Verdict.ERROR


def race_response(status_code, data=None, error=None):
    return Mock(
        status_code=status_code,
        data=data,
        duration_ms=10.0,
        error=error
    )


def race_config(parallelism=5):
    return Config(
        profile="full",
        confirm_disposable_db=True,
        parallelism=parallelism
    )


def audit_event(
    task_id=100,
    assignee=1,
    old_status="new",
    new_status="in_progress",
    action="status_changed"
):
    return {
        "task_id": task_id,
        "action": action,
        "old_value": {
            "status": old_status
        },
        "new_value": {
            "status": new_status,
            "assignee": assignee
        }
    }


@pytest.fixture(autouse=True)
def fake_clock(monkeypatch):
    clock = [0.0]

    def fake_monotonic():
        return clock[0]

    def fake_sleep(seconds):
        clock[0] += seconds

    monkeypatch.setattr(
        race, "monotonic", fake_monotonic
    )

    monkeypatch.setattr(
        race, "sleep", fake_sleep
    )

    return clock


def make_race_transport(
    mode="normal",
    login_status=200
):
    transport = Mock()
    lock = Lock()
    winners = {}

    def request(service, method, path, **kwargs):

        if path == "/auth/login":
            return race_response(
                login_status,
                {"access_token": "admin-token"}
            )

        if method == "POST" and path.endswith("/status"):
            task_id = int(path.split("/")[2])
            token = kwargs["token"]
            employee_id = int(token.split("-")[-1])

            with lock:

                if mode == "network":
                    return race_response(
                        None,
                        error="Connection failed"
                    )

                if mode == "server_error":
                    return race_response(500)

                if mode == "all_denied":
                    return race_response(409)

                if mode in (
                    "multiple_success",
                    "multiple_success_final_error"
                ):
                    winners[task_id] = employee_id
                    return race_response(200)

                if task_id not in winners:
                    winners[task_id] = employee_id
                    return race_response(200)

                return race_response(409)

        if method == "GET" and path.startswith("/tasks/"):
            task_id = int(path.split("/")[2])

            if mode in (
                "final_error",
                "multiple_success_final_error"
            ):
                return race_response(500)

            if mode == "invalid_task_data":
                return race_response(200, [])

            return race_response(
                200,
                {
                    "id": task_id,
                    "status": (
                        "new"
                        if mode == "wrong_status"
                        else "in_progress"
                    ),
                    "assignee": (
                        999
                        if mode == "wrong_assignee"
                        else winners.get(task_id)
                    )
                }
            )

        if service == "audit" and path == "/audit":
            task_id = kwargs["params"]["task_id"]

            if mode == "audit_error":
                return race_response(500)

            if mode == "audit_network":
                return race_response(None)

            if mode == "invalid_audit_data":
                return race_response(200, {})

            created = audit_event(
                task_id=task_id,
                action="task_created"
            )

            if (
                mode == "missing_audit"
                or task_id not in winners
            ):
                return race_response(
                    200,
                    [created]
                )

            event = audit_event(
                task_id=task_id,
                assignee=winners[task_id]
            )

            if mode == "duplicate_audit":
                return race_response(
                    200,
                    [created, event, event.copy()]
                )

            if mode == "wrong_audit_assignee":
                event["new_value"]["assignee"] = 999

            if mode == "wrong_audit_status":
                event["new_value"]["status"] = "done"

            if mode == "wrong_audit_old_status":
                event["old_value"]["status"] = "rejected"

            return race_response(
                200,
                [created, event]
            )

        raise AssertionError(
            f"Unexpected request: {method} {path}"
        )

    transport.request.side_effect = request

    return transport


@pytest.fixture
def race_fixtures():
    with patch.object(race, "Fixtures") as factory:

        fixtures = factory.return_value

        fixtures.create_department.return_value = {
            "id": 2
        }

        fixtures.create_employee.side_effect = [
            {
                "id": employee_id,
                "token": f"employee-{employee_id}"
            }
            for employee_id in range(1, WORKERS + 1)
        ]

        fixtures.create_task.side_effect = [
            {
                "id": task_id,
                "status": "new",
                "assignee": None
            }
            for task_id in range(100, 100 + ROUNDS)
        ]

        yield fixtures


def test_race_insufficient_parallelism():
    transport = Mock()

    results = race.run(
        transport,
        "admin",
        "synthetic-password",
        race_config(parallelism=2)
    )

    assert results
    assert results[0].verdict == Verdict.SKIP

    transport.request.assert_not_called()


def test_race_login_failure():
    results = race.run(
        make_race_transport(login_status=401),
        "admin",
        "synthetic-password",
        race_config()
    )

    assert any(
        result.verdict == Verdict.ERROR
        for result in results
    )


def test_race_successful_rounds(race_fixtures):
    transport = make_race_transport()

    results = race.run(
        transport,
        "admin",
        "synthetic-password",
        race_config()
    )

    assert len(results) == ROUNDS * 3 + 1

    assert all(
        result.verdict == Verdict.PASS
        for result in results
    )

    assert race_fixtures.create_task.call_count == ROUNDS
    assert race_fixtures.create_employee.call_count == WORKERS

    status_requests = [
        call
        for call in transport.request.call_args_list
        if call.args[1] == "POST"
        and call.args[2].endswith("/status")
    ]

    assert len(status_requests) == ROUNDS * WORKERS

    audit_results = [
        result
        for result in results
        if "события аудита" in result.name
    ]

    assert len(audit_results) == ROUNDS
    assert results[-1].verdict == Verdict.PASS


@pytest.mark.parametrize(
    "mode",
    [
        "multiple_success",
        "all_denied",
        "server_error",
        "wrong_status",
        "wrong_assignee"
    ]
)
def test_race_detects_violations(
    race_fixtures,
    mode
):
    results = race.run(
        make_race_transport(mode=mode),
        "admin",
        "synthetic-password",
        race_config()
    )

    assert any(
        result.verdict == Verdict.FAIL
        for result in results
    )

    assert results[-1].verdict == Verdict.FAIL


@pytest.mark.parametrize(
    "mode",
    ["network", "final_error"]
)
def test_race_detects_request_errors(
    race_fixtures,
    mode
):
    results = race.run(
        make_race_transport(mode=mode),
        "admin",
        "synthetic-password",
        race_config()
    )

    assert any(
        result.verdict == Verdict.ERROR
        for result in results
    )

    assert results[-1].verdict == Verdict.ERROR


def test_race_fixture_exception(race_fixtures):
    race_fixtures.create_department.side_effect = (
        RuntimeError("Synthetic fixture error")
    )

    results = race.run(
        make_race_transport(),
        "admin",
        "synthetic-password",
        race_config()
    )

    assert any(
        result.verdict == Verdict.ERROR
        for result in results
    )


def test_filter_status_events():
    correct = audit_event()

    events = [
        correct,
        audit_event(task_id=101),
        audit_event(action="task_created")
    ]

    assert get_status_events(events, 100) == [correct]


def test_filter_empty_events():
    assert get_status_events([], 100) == []


def test_valid_audit_event():
    assert valid_audit_event(
        [audit_event()],
        [1]
    )


def test_missing_audit_event():
    assert not valid_audit_event([], [1])


def test_duplicate_audit_event():
    assert not valid_audit_event(
        [audit_event(), audit_event()],
        [1]
    )


@pytest.mark.parametrize(
    "winners",
    [[], [1, 2]]
)
def test_invalid_audit_winners(winners):
    assert not valid_audit_event(
        [audit_event()],
        winners
    )


def test_audit_wrong_assignee():
    assert not valid_audit_event(
        [audit_event(assignee=999)],
        [1]
    )


def test_audit_wrong_old_status():
    assert not valid_audit_event(
        [audit_event(old_status="done")],
        [1]
    )


def test_audit_wrong_new_status():
    assert not valid_audit_event(
        [audit_event(new_status="done")],
        [1]
    )


@pytest.mark.parametrize(
    "field",
    ["old_value", "new_value"]
)
def test_invalid_audit_value(field):
    event = audit_event()
    event[field] = None

    assert not valid_audit_event(
        [event],
        [1]
    )


def test_poll_delayed_event(fake_clock):
    transport = Mock()

    transport.request.side_effect = [
        race_response(200, []),
        race_response(200, []),
        race_response(200, [audit_event()])
    ]

    events = poll_audit_events(
        transport,
        "admin-token",
        100,
        timeout=1
    )

    assert len(events) == 1
    assert transport.request.call_count == 3
    assert fake_clock[0] == 1


def test_poll_missing_event(fake_clock):
    transport = Mock()

    transport.request.return_value = (
        race_response(200, [])
    )

    events = poll_audit_events(
        transport,
        "admin-token",
        100,
        timeout=1
    )

    assert events == []
    assert fake_clock[0] == 1


def test_poll_delayed_duplicate(fake_clock):
    transport = Mock()

    transport.request.side_effect = [
        race_response(200, [audit_event()]),
        race_response(
            200,
            [audit_event(), audit_event()]
        )
    ]

    events = poll_audit_events(
        transport,
        "admin-token",
        100,
        timeout=5
    )

    assert len(events) == 2
    assert fake_clock[0] == 0.5


@pytest.mark.parametrize(
    "status",
    [401, 403, 500, None]
)
def test_poll_http_error(status):
    transport = Mock()

    transport.request.return_value = (
        race_response(status)
    )

    with pytest.raises(RuntimeError):
        poll_audit_events(
            transport,
            "admin-token",
            100
        )


def test_poll_invalid_response():
    transport = Mock()

    transport.request.return_value = (
        race_response(200, {})
    )

    with pytest.raises(RuntimeError):
        poll_audit_events(
            transport,
            "admin-token",
            100
        )


@pytest.mark.parametrize(
    "mode",
    [
        "missing_audit",
        "duplicate_audit",
        "wrong_audit_assignee",
        "wrong_audit_status",
        "wrong_audit_old_status"
    ]
)
def test_race_audit_violations(
    race_fixtures,
    mode
):
    results = race.run(
        make_race_transport(mode=mode),
        "admin",
        "synthetic-password",
        race_config()
    )

    audit_results = [
        result
        for result in results
        if "события аудита" in result.name
    ]

    assert len(audit_results) == ROUNDS

    assert all(
        result.verdict == Verdict.FAIL
        for result in audit_results
    )

    assert results[-1].verdict == Verdict.FAIL


@pytest.mark.parametrize(
    "mode",
    [
        "audit_error",
        "audit_network",
        "invalid_audit_data"
    ]
)
def test_race_audit_errors(
    race_fixtures,
    mode
):
    results = race.run(
        make_race_transport(mode=mode),
        "admin",
        "synthetic-password",
        race_config()
    )

    audit_results = [
        result
        for result in results
        if "события аудита" in result.name
    ]

    assert len(audit_results) == ROUNDS

    assert all(
        result.verdict == Verdict.ERROR
        for result in audit_results
    )

    assert results[-1].verdict == Verdict.ERROR


def test_race_invalid_task_data(race_fixtures):
    results = race.run(
        make_race_transport(
            mode="invalid_task_data"
        ),
        "admin",
        "synthetic-password",
        race_config()
    )

    assert results[-1].verdict == Verdict.ERROR


def test_race_failure_with_request_error(race_fixtures):
    results = race.run(
        make_race_transport(
            mode="multiple_success_final_error"
        ),
        "admin",
        "synthetic-password",
        race_config()
    )

    assert any(
        result.verdict == Verdict.ERROR
        for result in results
    )

    assert any(
        result.verdict == Verdict.FAIL
        for result in results
    )

    assert results[-1].verdict == Verdict.FAIL
    assert "Нарушений: 20" in results[-1].actual
    assert "Ошибок: 20" in results[-1].actual
    assert "100.00%" in results[-1].actual