from unittest.mock import Mock

import pytest

from bankscope.config import Config
from bankscope.scenarios.fixtures import Fixtures


@pytest.fixture
def transport():
    return Mock()


@pytest.fixture
def fixtures(transport):
    config = Config(
        profile="full",
        confirm_disposable_db=True
    )

    return Fixtures(
        transport,
        "test-admin-token",
        config
    )


def response(status_code, data=None):
    return Mock(
        status_code=status_code,
        data=data
    )


def test_mutations_disabled(transport):
    with pytest.raises(RuntimeError):
        Fixtures(
            transport,
            "test-token",
            Config()
        )


def test_request_success(fixtures, transport):
    transport.request.return_value = response(
        200, {"id": 1}
    )

    result = fixtures.request(
        "GET", "/tasks/1", "test-token"
    )

    assert result == {"id": 1}


def test_request_network_error(fixtures, transport):
    transport.request.return_value = response(None)

    with pytest.raises(RuntimeError):
        fixtures.request(
            "GET", "/tasks/1", "test-token"
        )


def test_request_unexpected_status(fixtures, transport):
    transport.request.return_value = response(403)

    with pytest.raises(RuntimeError):
        fixtures.request(
            "GET", "/tasks/1", "test-token"
        )


def test_create_department(fixtures, transport):
    transport.request.return_value = response(
        201, {"id": 10}
    )

    result = fixtures.create_department("test")

    assert result["id"] == 10

    args = transport.request.call_args

    assert args.args == (
        "task", "POST", "/departments"
    )

    assert args.kwargs["token"] == "test-admin-token"
    assert args.kwargs["json"]["name"].startswith("test")


def test_create_employee(fixtures, transport):
    transport.request.side_effect = [
        response(201, {"id": 20, "role": "employee"}),
        response(200, {"access_token": "employee-token"})
    ]

    result = fixtures.create_employee(10)

    assert result["id"] == 20
    assert result["token"] == "employee-token"
    assert transport.request.call_count == 2

    create_call, login_call = transport.request.call_args_list

    payload = create_call.kwargs["json"]
    credentials = login_call.kwargs["json"]

    assert payload["department_id"] == 10
    assert payload["role"] == "employee"
    assert credentials["login"] == payload["login"]
    assert credentials["password"] == payload["password"]


def test_create_manager(fixtures, transport):
    transport.request.side_effect = [
        response(201, {"id": 30, "role": "manager"}),
        response(200, {"access_token": "manager-token"})
    ]

    result = fixtures.create_employee(10, "manager")

    assert result["role"] == "manager"
    assert result["token"] == "manager-token"

    first_call = transport.request.call_args_list[0]

    assert first_call.kwargs["json"]["role"] == "manager"


def test_assign_manager(fixtures, transport):
    transport.request.return_value = response(
        200, {"id": 10, "manager_id": 30}
    )

    result = fixtures.assign_manager(10, 30)

    assert result["manager_id"] == 30

    transport.request.assert_called_once_with(
        "task",
        "PATCH",
        "/departments/10/manager",
        token="test-admin-token",
        json={"manager_id": 30}
    )


def test_create_task(fixtures, transport):
    transport.request.return_value = response(
        201, {"id": 100}
    )

    result = fixtures.create_task("author-token", 10)

    assert result["id"] == 100

    args = transport.request.call_args

    assert args.kwargs["token"] == "author-token"
    assert args.kwargs["json"]["to_department"] == 10


def test_create_task_with_assignee(fixtures, transport):
    transport.request.return_value = response(
        201, {"id": 101}
    )

    fixtures.create_task("author-token", 10, 20)

    payload = transport.request.call_args.kwargs["json"]

    assert payload["assignee"] == 20


def test_create_environment(fixtures):
    fixtures.create_department = Mock(
        side_effect=[
            {"id": 1},
            {"id": 2},
            {"id": 3}
        ]
    )

    fixtures.create_employee = Mock(
        side_effect=[
            {"id": 11},
            {"id": 12},
            {"id": 21},
            {"id": 22},
            {"id": 31},
            {"id": 32}
        ]
    )

    fixtures.assign_manager = Mock()

    result = fixtures.create_environment()

    assert set(result) == {"A", "B", "C"}

    assert result["A"]["department"]["id"] == 1
    assert result["A"]["manager"]["id"] == 11
    assert result["A"]["employee"]["id"] == 12

    assert result["B"]["department"]["id"] == 2
    assert result["C"]["department"]["id"] == 3

    assert fixtures.create_department.call_count == 3
    assert fixtures.create_employee.call_count == 6
    assert fixtures.assign_manager.call_count == 3