from dataclasses import replace

from bankscope.analysis import CheckResult, Verdict
from bankscope.generators import (
    task_payload,
    invalid_task_payloads,
    boundary_task_payloads
)
from bankscope.scenarios.fixtures import Fixtures
from bankscope.scenarios.authentication import make_result


MODULE = "validation"


def run(transport, login=None, password=None, config=None):
    results = []

    if config is None or not config.mutations_allowed:
        return [
            CheckResult(
                module=MODULE,
                name="Validation checks",
                verdict=Verdict.SKIP,
                expected="Disposable database confirmed",
                actual="Confirmation missing",
                duration_ms=0,
                recommendation="Use --confirm-disposable-db"
            )
        ]

    def check(name, response, expected_codes):
        result = make_result(
            name,
            response,
            expected_codes
        )

        results.append(
            replace(result, module=MODULE)
        )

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

        author_token = env["A"]["employee"]["token"]
        department_id = env["B"]["department"]["id"]

        response = transport.request(
            "task",
            "POST",
            "/tasks",
            token=author_token,
            json=task_payload(department_id)
        )

        check("Valid task creation", response, [201])

        for name, payload in boundary_task_payloads(
            department_id
        ):
            response = transport.request(
                "task",
                "POST",
                "/tasks",
                token=author_token,
                json=payload
            )

            check(
                f"Boundary: {name}",
                response,
                [201]
            )

        for name, payload in invalid_task_payloads(
            department_id
        ):
            response = transport.request(
                "task",
                "POST",
                "/tasks",
                token=author_token,
                json=payload
            )

            check(
                f"Invalid: {name}",
                response,
                [422]
            )

        malformed_cases = [
            ("Broken JSON", '{"title":'),
            ("Empty JSON object", '{}'),
            ("JSON array", '[]'),
            ("JSON string", '"invalid"'),
            ("JSON null", 'null')
        ]

        for name, content in malformed_cases:
            response = transport.request(
                "task",
                "POST",
                "/tasks",
                token=author_token,
                headers={
                    "Content-Type": "application/json"
                },
                content=content
            )

            check(name, response, [422])

    except Exception as exc:
        results.append(
            CheckResult(
                module=MODULE,
                name="Validation execution",
                verdict=Verdict.ERROR,
                expected="Scenario completed",
                actual=type(exc).__name__,
                duration_ms=0,
                recommendation="Check test environment"
            )
        )

    return results