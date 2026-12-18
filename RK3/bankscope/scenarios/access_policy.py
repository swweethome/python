from dataclasses import replace

from bankscope.analysis import CheckResult, Verdict
from bankscope.scenarios.fixtures import Fixtures
from bankscope.scenarios.authentication import make_result


MODULE = "access_policy"


def run(transport, login=None, password=None, config=None):
    results = []

    if config is None or not config.mutations_allowed:
        return [
            CheckResult(
                module=MODULE,
                name="Access revocation checks",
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

        admin_token = auth.data["access_token"]

        fixtures = Fixtures(
            transport,
            admin_token,
            config
        )

        env = fixtures.create_environment()

        employee = env["A"]["employee"]
        old_token = employee["token"]

        routes = [
            ("task", "/auth/me"),
            ("task", "/tasks"),
            ("notification", "/notifications")
        ]

        available_routes = []

        for service, path in routes:
            response = transport.request(
                service,
                "GET",
                path,
                token=old_token
            )

            results.append(
                replace(
                    make_result(
                        f"Before deactivation: {path}",
                        response,
                        [200]
                    ),
                    module=MODULE
                )
            )

            if response.status_code == 200:
                available_routes.append(
                    (service, path)
                )

        if not available_routes:
            raise RuntimeError("No accessible routes")

        response = transport.request(
            "task",
            "PATCH",
            f"/employees/{employee['id']}/state",
            token=admin_token,
            json={"is_active": False}
        )

        results.append(
            replace(
                make_result(
                    "Employee deactivation",
                    response,
                    [200]
                ),
                module=MODULE
            )
        )

        if response.status_code != 200:
            raise RuntimeError("Deactivation failed")

        if response.data.get("is_active") is not False:
            raise RuntimeError(
                "Employee remains active"
            )

        for service, path in available_routes:
            response = transport.request(
                service,
                "GET",
                path,
                token=old_token
            )

            code = response.status_code

            if code in (401, 403):
                verdict = Verdict.PASS

            elif 200 <= code < 300:
                verdict = Verdict.POLICY_FAIL

            else:
                verdict = Verdict.ERROR

            results.append(
                CheckResult(
                    module=MODULE,
                    name=f"Old JWT after deactivation: {path}",
                    verdict=verdict,
                    expected="401 or 403",
                    actual=str(code),
                    duration_ms=0,
                    recommendation=(
                        "Implement active account checks "
                        "or token revocation"
                        if verdict == Verdict.POLICY_FAIL
                        else ""
                    )
                )
            )

    except Exception as exc:
        results.append(
            CheckResult(
                module=MODULE,
                name="Access policy execution",
                verdict=Verdict.ERROR,
                expected="Scenario completed",
                actual=type(exc).__name__,
                duration_ms=0,
                recommendation="Check scenario prerequisites"
            )
        )

    return results