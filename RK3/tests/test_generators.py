from bankscope.generators import (
    unique_name,
    department_payload,
    employee_payload,
    task_payload,
    manager_payload,
    status_payload,
    transfer_payload,
    invalid_task_payloads,
    boundary_task_payloads
)


def test_unique_name_prefix():
    name = unique_name("test")

    assert name.startswith("test_")


def test_unique_names():
    names = {
        unique_name("test")
        for _ in range(100)
    }

    assert len(names) == 100


def test_department_payload():
    payload = department_payload()

    assert 2 <= len(payload["name"]) <= 100
    assert 2 <= len(payload["code"]) <= 20
    assert payload["code"][0].isalpha()


def test_department_custom_prefix():
    payload = department_payload("BankScope")

    assert payload["name"].startswith("BankScope")


def test_employee_payload():
    payload = employee_payload(1)

    assert payload["department_id"] == 1
    assert payload["role"] == "employee"
    assert 3 <= len(payload["login"]) <= 50
    assert 8 <= len(payload["password"]) <= 128
    assert 2 <= len(payload["full_name"]) <= 120


def test_employee_manager_role():
    payload = employee_payload(2, "manager")

    assert payload["department_id"] == 2
    assert payload["role"] == "manager"


def test_employee_admin_role():
    payload = employee_payload(3, "admin")

    assert payload["department_id"] == 3
    assert payload["role"] == "admin"


def test_employee_unique_credentials():
    first = employee_payload(1)
    second = employee_payload(1)

    assert first["login"] != second["login"]
    assert first["password"] != second["password"]


def test_task_payload():
    payload = task_payload(1)

    assert payload["to_department"] == 1
    assert payload["assignee"] is None
    assert payload["priority"] == "medium"
    assert 1 <= len(payload["title"]) <= 200
    assert 1 <= len(payload["description"]) <= 10000


def test_task_with_assignee():
    payload = task_payload(2, assignee=5)

    assert payload["to_department"] == 2
    assert payload["assignee"] == 5


def test_manager_payload():
    assert manager_payload(7) == {
        "manager_id": 7
    }


def test_status_payload():
    payload = status_payload("in_progress")

    assert payload["status"] == "in_progress"
    assert payload["comment"] is None


def test_status_payload_with_comment():
    payload = status_payload(
        "rejected",
        "Rejection reason"
    )

    assert payload["status"] == "rejected"
    assert payload["comment"] == "Rejection reason"


def test_transfer_payload():
    payload = transfer_payload(3)

    assert payload["to_department"] == 3
    assert payload["assignee"] is None
    assert len(payload["comment"]) > 0


def test_transfer_with_assignee():
    payload = transfer_payload(3, assignee=10)

    assert payload["to_department"] == 3
    assert payload["assignee"] == 10


def test_invalid_payload_count():
    cases = invalid_task_payloads(1)

    assert len(cases) == 13


def test_invalid_title_values():
    cases = dict(invalid_task_payloads(1))

    assert cases["empty_title"]["title"] == ""
    assert cases["null_title"]["title"] is None
    assert cases["numeric_title"]["title"] == 123
    assert len(cases["long_title"]["title"]) == 201
    assert "title" not in cases["missing_title"]


def test_invalid_description_values():
    cases = dict(invalid_task_payloads(1))

    assert cases["empty_description"]["description"] == ""
    assert len(
        cases["long_description"]["description"]
    ) == 10001


def test_invalid_priority():
    cases = dict(invalid_task_payloads(1))

    assert cases["invalid_priority"]["priority"] == "unknown"


def test_invalid_deadline():
    cases = dict(invalid_task_payloads(1))

    assert cases["invalid_deadline"]["deadline"] == "invalid"


def test_invalid_department():
    cases = dict(invalid_task_payloads(1))

    assert cases["negative_department"]["to_department"] == -1
    assert cases["zero_department"]["to_department"] == 0


def test_invalid_assignee():
    cases = dict(invalid_task_payloads(1))

    assert cases["invalid_assignee"]["assignee"] == -1


def test_extra_field():
    cases = dict(invalid_task_payloads(1))

    assert cases["extra_field"]["unexpected"] is True


def test_boundary_payload_count():
    cases = boundary_task_payloads(1)

    assert len(cases) == 8


def test_boundary_title():
    cases = dict(boundary_task_payloads(1))

    assert len(cases["min_title"]["title"]) == 1
    assert len(cases["max_title"]["title"]) == 200


def test_boundary_description():
    cases = dict(boundary_task_payloads(1))

    assert len(
        cases["min_description"]["description"]
    ) == 1

    assert len(
        cases["max_description"]["description"]
    ) == 10000


def test_boundary_priorities():
    cases = dict(boundary_task_payloads(1))

    for priority in (
        "low",
        "medium",
        "high",
        "critical"
    ):
        assert cases[f"{priority}_priority"]["priority"] == priority


def test_payloads_are_independent():
    cases = dict(invalid_task_payloads(1))

    cases["empty_title"]["description"] = "Changed"

    assert cases["long_title"]["description"] != "Changed"