from dataclasses import replace

from bankscope.analysis import CheckResult, Verdict
from bankscope.generators import (
    department_payload,
    employee_payload,
    manager_payload
)
from bankscope.scenarios.fixtures import Fixtures
from bankscope.scenarios.authentication import make_result


MODULE = "authorization"


def run(transport, login=None, password=None, config=None):
    results = []

    if config is None or not config.mutations_allowed:
        return [
            CheckResult(
                module=MODULE,
                name="Authorization checks",
                verdict=Verdict.SKIP,
                expected="Disposable database confirmed",
                actual="Confirmation missing",
                duration_ms=0,
                recommendation="Use --confirm-disposable-db"
            )
        ]

    def check(name, method, path, token,
              expected_codes, payload=None):

        response = transport.request(
            "task",
            method,
            path,
            token=token,
            json=payload
        )

        result = make_result(
            name,
            response,
            expected_codes
        )

        results.append(
            replace(result, module=MODULE)
        )

        return response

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

        admin_token = auth.data["access_token"]

        fixtures = Fixtures(
            transport,
            admin_token,
            config
        )

        env = fixtures.create_environment()

        author = env["A"]["employee"]
        executor = env["B"]["employee"]
        outsider = env["C"]["employee"]

        department_b = env["B"]["department"]["id"]

        task = fixtures.create_task(
            author["token"],
            department_b
        )

        task_id = task["id"]
        path = f"/tasks/{task_id}"

        matrix = [
            (
                "Admin creates department",
                "POST", "/departments",
                admin_token, [201],
                department_payload()
            ),
            (
                "Employee cannot create department",
                "POST", "/departments",
                author["token"], [403],
                department_payload()
            ),
            (
                "Admin creates employee",
                "POST", "/employees",
                admin_token, [201],
                employee_payload(department_b)
            ),
            (
                "Employee cannot create employee",
                "POST", "/employees",
                author["token"], [403],
                employee_payload(department_b)
            ),
            (
                "Admin assigns manager",
                "PATCH",
                f"/departments/{department_b}/manager",
                admin_token, [200],
                manager_payload(env["B"]["manager"]["id"])
            ),
            (
                "Employee cannot assign manager",
                "PATCH",
                f"/departments/{department_b}/manager",
                author["token"], [403],
                manager_payload(env["B"]["manager"]["id"])
            ),
            (
                "Author reads own task",
                "GET", path,
                author["token"], [200], None
            ),
            (
                "Executor reads department task",
                "GET", path,
                executor["token"], [200], None
            ),
            (
                "Manager reads department task",
                "GET", path,
                env["B"]["manager"]["token"], [200], None
            ),
            (
                "Outsider cannot read task",
                "GET", path,
                outsider["token"], [403, 404], None
            ),
            (
                "Outsider cannot update task",
                "PATCH", path,
                outsider["token"], [403, 404],
                {"description": "Unauthorized modification"}
            ),
            (
                "Outsider cannot read comments",
                "GET", f"{path}/comments",
                outsider["token"], [403, 404], None
            ),
            (
                "Outsider cannot add comment",
                "POST", f"{path}/comments",
                outsider["token"], [403, 404],
                {"text": "Unauthorized comment"}
            ),
            (
                "Outsider cannot take task",
                "POST", f"{path}/status",
                outsider["token"], [403, 404],
                {"status": "in_progress"}
            ),
            (
                "Outsider cannot transfer task",
                "POST", f"{path}/transfer",
                outsider["token"], [403, 404],
                {
                    "to_department":
                        env["C"]["department"]["id"],
                    "comment": "Unauthorized transfer"
                }
            )
        ]

        for case in matrix:
            check(*case)

        response = transport.request(
            "task",
            "GET",
            "/tasks",
            token=outsider["token"]
        )

        if response.status_code == 200:
            visible_ids = {
                item["id"] for item in response.data
            }

            leaked = task_id in visible_ids

            results.append(
                CheckResult(
                    module=MODULE,
                    name="Task list isolation",
                    verdict=(
                        Verdict.FAIL if leaked
                        else Verdict.PASS
                    ),
                    expected="Foreign task is hidden",
                    actual=(
                        "Foreign task is visible" if leaked
                        else "Foreign task is hidden"
                    ),
                    duration_ms=0,
                    recommendation=(
                        "Filter tasks by access permissions"
                        if leaked else ""
                    )
                )
            )
        else:
            results.append(
                replace(
                    make_result(
                        "Outsider task list",
                        response,
                        [200]
                    ),
                    module=MODULE
                )
            )

    except Exception as exc:
        results.append(
            CheckResult(
                module=MODULE,
                name="Authorization execution",
                verdict=Verdict.ERROR,
                expected="Scenario completed",
                actual=type(exc).__name__,
                duration_ms=0,
                recommendation="Check test environment"
            )
        )

    return results