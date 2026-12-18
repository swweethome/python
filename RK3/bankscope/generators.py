from uuid import uuid4
from secrets import token_urlsafe


def unique_name(prefix):
    return f"{prefix}_{uuid4().hex[:10]}"


def department_payload(prefix="audit"):
    return {
        "name": unique_name(prefix),
        "code": unique_name("dep")
    }


def employee_payload(department_id, role="employee"):
    return {
        "login": unique_name("user"),
        "full_name": unique_name("Test User"),
        "password": token_urlsafe(18),
        "department_id": department_id,
        "role": role
    }


def task_payload(to_department, assignee=None):
    return {
        "title": unique_name("Audit task"),
        "description": "Synthetic BankScope test task",
        "to_department": to_department,
        "assignee": assignee,
        "priority": "medium"
    }


def manager_payload(manager_id):
    return {
        "manager_id": manager_id
    }


def status_payload(status, comment=None):
    return {
        "status": status,
        "comment": comment
    }


def transfer_payload(to_department, assignee=None):
    return {
        "to_department": to_department,
        "assignee": assignee,
        "comment": "Synthetic transfer test"
    }


def invalid_task_payloads(to_department):
    base = task_payload(to_department)

    return [
        ("empty_title", {**base, "title": ""}),
        ("null_title", {**base, "title": None}),
        ("numeric_title", {**base, "title": 123}),
        ("long_title", {**base, "title": "A" * 201}),
        ("empty_description", {**base, "description": ""}),
        ("long_description", {
            **base, "description": "A" * 10001
        }),
        ("invalid_priority", {**base, "priority": "unknown"}),
        ("invalid_deadline", {**base, "deadline": "invalid"}),
        ("negative_department", {**base, "to_department": -1}),
        ("zero_department", {**base, "to_department": 0}),
        ("invalid_assignee", {**base, "assignee": -1}),
        ("extra_field", {**base, "unexpected": True}),
        ("missing_title", {
            key: value for key, value in base.items()
            if key != "title"
        })
    ]


def boundary_task_payloads(to_department):
    base = task_payload(to_department)

    return [
        ("min_title", {**base, "title": "A"}),
        ("max_title", {**base, "title": "A" * 200}),
        ("min_description", {**base, "description": "A"}),
        ("max_description", {
            **base, "description": "A" * 10000
        }),
        ("low_priority", {**base, "priority": "low"}),
        ("medium_priority", {**base, "priority": "medium"}),
        ("high_priority", {**base, "priority": "high"}),
        ("critical_priority", {**base, "priority": "critical"})
    ]