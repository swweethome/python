from bankscope.analysis import CheckResult, Verdict, classify


EXPECTED_ROUTES = {
    "task": {
        "/health": {"get"},
        "/auth/login": {"post"},
        "/auth/me": {"get"},
        "/departments": {"get", "post"},
        "/departments/{department_id}/manager": {"patch"},
        "/employees": {"get", "post"},
        "/employees/{employee_id}/state": {"patch"},
        "/tasks": {"get", "post"},
        "/tasks/{task_id}": {"get", "patch"},
        "/tasks/{task_id}/status": {"post"},
        "/tasks/{task_id}/transfer": {"post"},
        "/tasks/{task_id}/comments": {"get", "post"},
    },
    "notification": {
        "/health": {"get"},
        "/events": {"post"},
        "/notifications": {"get"},
        "/notifications/{notification_id}/read": {"post"},
    },
    "audit": {
        "/health": {"get"},
        "/events": {"post"},
        "/audit": {"get"},
    },
}


def run(transport):
    results = []

    for service, routes in EXPECTED_ROUTES.items():
        health = transport.request(service, "GET", "/health")

        results.append(
            CheckResult(
                module="availability",
                name=f"{service}: доступность",
                verdict=classify(health.status_code, {200}),
                expected="HTTP 200",
                actual=health.error or f"HTTP {health.status_code}",
                duration_ms=health.duration_ms,
                recommendation="Проверить доступность сервиса",
            )
        )

        response = transport.request(
            service, "GET", "/openapi.json"
        )

        verdict = classify(response.status_code, {200})

        paths = None

        if verdict == Verdict.PASS:
            if isinstance(response.data, dict):
                paths = response.data.get("paths")

            if not isinstance(paths, dict):
                verdict = Verdict.ERROR

        results.append(
            CheckResult(
                module="availability",
                name=f"{service}: загрузка OpenAPI",
                verdict=verdict,
                expected="HTTP 200 и корректная спецификация",
                actual=(
                    response.error
                    or f"HTTP {response.status_code}; "
                    f"paths: {isinstance(paths, dict)}"
                ),
                duration_ms=response.duration_ms,
                recommendation="Проверить спецификацию OpenAPI",
            )
        )

        if verdict != Verdict.PASS:
            results.append(
                CheckResult(
                    module="availability",
                    name=f"{service}: проверка маршрутов",
                    verdict=Verdict.SKIP,
                    expected="Наличие обязательных маршрутов",
                    actual="Спецификация недоступна",
                )
            )
            continue

        for path, methods in routes.items():
            for method in sorted(methods):
                operations = paths.get(path, {})
                exists = (
                    isinstance(operations, dict)
                    and method in operations
                )

                results.append(
                    CheckResult(
                        module="availability",
                        name=f"{service}: {method.upper()} {path}",
                        verdict=(
                            Verdict.PASS if exists
                            else Verdict.FAIL
                        ),
                        expected="Маршрут присутствует",
                        actual=(
                            "Маршрут найден"
                            if exists
                            else "Маршрут отсутствует"
                        ),
                        recommendation="Проверить контракт API",
                    )
                )

    return results