from dataclasses import replace

from bankscope.analysis import CheckResult, Verdict
from bankscope.generators import (
    status_payload,
    transfer_payload
)
from bankscope.scenarios.fixtures import Fixtures
from bankscope.scenarios.authentication import make_result


MODULE = "integrity"

TRACKED_FIELDS = (
    "status",
    "assignee",
    "to_department",
    "description",
    "title",
    "priority",
    "deadline",
    "updated_at",
    "version"
)


def snapshot(task):
    return {
        field: task[field]
        for field in TRACKED_FIELDS
        if field in task
    }


def changed_fields(before, after):
    return sorted(
        field
        for field in before.keys() | after.keys()
        if before.get(field) != after.get(field)
        or (field in before) != (field in after)
    )


def run(transport, login=None, password=None, config=None):
    results = []

    if config is None or not config.mutations_allowed:
        return [
            CheckResult(
                module=MODULE,
                name="Integrity checks",
                verdict=Verdict.SKIP,
                expected="Disposable database confirmed",
                actual="Confirmation missing",
                duration_ms=0,
                recommendation="Use --confirm-disposable-db"
            )
        ]

    try:
        auth = transport.request(
            "task",
            "POST",
            "/auth/login",
            json={
                "login": login,
                "password": password
            }
        )

        if auth.status_code != 200:
            raise RuntimeError("Administrator login failed")

        fixtures = Fixtures(
            transport,
            auth.data["access_token"],
            config
        )

        env = fixtures.create_environment()

        author = env["A"]["employee"]["token"]
        outsider = env["C"]["employee"]["token"]

        department_b = env["B"]["department"]["id"]
        department_c = env["C"]["department"]["id"]

        cases = [
            (
                "Unauthorized description update",
                "PATCH",
                "",
                outsider,
                {"description": "Unauthorized change"},
                [403, 404]
            ),
            (
                "Unauthorized priority update",
                "PATCH",
                "",
                outsider,
                {"priority": "critical"},
                [403, 404]
            ),
            (
                "Unauthorized status change",
                "POST",
                "/status",
                outsider,
                status_payload("in_progress"),
                [403, 404]
            ),
            (
                "Unauthorized transfer",
                "POST",
                "/transfer",
                outsider,
                transfer_payload(department_c),
                [403, 404]
            ),
            (
                "Forbidden new to done",
                "POST",
                "/status",
                author,
                status_payload("done"),
                [400, 403, 409, 422]
            ),
            (
                "Invalid priority",
                "PATCH",
                "",
                author,
                {"priority": "invalid"},
                [422]
            )
        ]

        for name, method, suffix, token, payload, codes in cases:

            task = fixtures.create_task(
                author,
                department_b
            )

            task_id = task["id"]
            path = f"/tasks/{task_id}"

            before = snapshot(
                fixtures.request(
                    "GET",
                    path,
                    author
                )
            )

            response = transport.request(
                "task",
                method,
                path + suffix,
                token=token,
                json=payload
            )

            results.append(
                replace(
                    make_result(name, response, codes),
                    module=MODULE
                )
            )

            after = snapshot(
                fixtures.request(
                    "GET",
                    path,
                    author
                )
            )

            changes = changed_fields(before, after)

            results.append(
                CheckResult(
                    module=MODULE,
                    name=f"{name}: data integrity",
                    verdict=(
                        Verdict.FAIL
                        if changes
                        else Verdict.PASS
                    ),
                    expected="No changes",
                    actual=(
                        ", ".join(changes)
                        if changes
                        else "No changes"
                    ),
                    duration_ms=0,
                    recommendation=(
                        "Review authorization and transaction rollback"
                        if changes else ""
                    )
                )
            )

    except Exception as exc:
        results.append(
            CheckResult(
                module=MODULE,
                name="Integrity execution",
                verdict=Verdict.ERROR,
                expected="Scenario completed",
                actual=type(exc).__name__,
                duration_ms=0,
                recommendation="Check scenario prerequisites"
            )
        )

    return results