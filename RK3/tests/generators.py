from bankscope.generators import (
    unique_name,
    department_payload,
    employee_payload,
    task_payload,
    invalid_task_payloads,
    boundary_task_payloads,
    status_payload,
    transfer_payload,
    manager_payload
)


def test_unique_name():
    assert unique_name("test") != unique_name("test")


def test_department_payload():
    data = department_payload()

    assert "name" in data
    assert "code" in data
    assert len(data["code"]) <= 20


def test_employee_payload():
    data = employee_payload(1)

    assert data["department_id"] == 1
    assert data["role"] == "employee"
    assert len(data["password"]) >= 8


def test_manager_role():
    data = employee_payload(1, "manager")

    assert data["role"] == "manager"


def test_task_payload():
    data = task_payload(2)

    assert data["to_department"] == 2
    assert data["priority"] == "medium"
    assert data["assignee"] is None


def test_invalid_cases():
    cases = dict(invalid_task_payloads(1))

    assert len(cases) == 13
    assert cases["empty_title"]["title"] == ""
    assert len(cases["long_title"]["title"]) == 201


def test_boundary_cases():
    cases = dict(boundary_task_payloads(1))

    assert len(cases) == 8
    assert len(cases["min_title"]["title"]) == 1
    assert len(cases["max_title"]["title"]) == 200


def test_status_payload():
    assert status_payload("done") == {
        "status": "done",
        "comment": None
    }


def test_transfer_payload():
    assert transfer_payload(2)["to_department"] == 2


def test_manager_payload():
    assert manager_payload(5) == {"manager_id": 5}