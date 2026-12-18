from uuid import uuid4
from time import time, sleep
import base64
import json

from bankscope.analysis import CheckResult, Verdict, classify


def make_result(name, response, expected_codes):
    verdict = classify(
        response.status_code,
        expected_codes,
    )

    return CheckResult(
        module="authentication",
        name=name,
        verdict=verdict,
        expected=f"HTTP {sorted(expected_codes)}",
        actual=response.error or f"HTTP {response.status_code}",
        duration_ms=response.duration_ms,
        recommendation="Проверить механизм аутентификации",
    )


def run(transport, login=None, password=None):
    results = []

    protected_routes = [
        ("task", "/auth/me"),
        ("task", "/tasks"),
        ("task", "/departments"),
        ("task", "/employees"),
        ("notification", "/notifications"),
        ("audit", "/audit"),
    ]

    for service, path in protected_routes:
        response = transport.request(
            service, "GET", path
        )

        results.append(
            make_result(
                f"{service}: {path} без токена",
                response,
                {401},
            )
        )

        response = transport.request(
            service,
            "GET",
            path,
            token="invalid.jwt.token",
        )

        results.append(
            make_result(
                f"{service}: {path} с некорректным JWT",
                response,
                {401},
            )
        )

    response = transport.request(
        "task",
        "POST",
        "/auth/login",
        json={
            "login": f"unknown_{uuid4().hex[:12]}",
            "password": "IncorrectPassword123!",
        },
    )

    results.append(
        make_result(
            "Вход с неверными учётными данными",
            response,
            {401},
        )
    )

    if not login or not password:
        results.append(
            CheckResult(
                module="authentication",
                name="Вход с корректными учётными данными",
                verdict=Verdict.SKIP,
                expected="HTTP 200 и JWT",
                actual="Учётные данные не переданы",
            )
        )
        return results

    response = transport.request(
        "task",
        "POST",
        "/auth/login",
        json={
            "login": login,
            "password": password,
        },
    )

    result = make_result(
        "Вход с корректными учётными данными",
        response,
        {200},
    )

    token = None

    if result.verdict == Verdict.PASS:
        if isinstance(response.data, dict):
            token = response.data.get("access_token")

        if not isinstance(token, str) or not token:
            result.verdict = Verdict.FAIL
            result.actual = "HTTP 200, но JWT отсутствует"
            token = None
        else:
            result.actual = "HTTP 200, JWT получен"

    results.append(result)

    if token:
        response = transport.request(
            "task",
            "GET",
            "/auth/me",
            token=token,
        )

        results.append(
            make_result(
                "Запрос с корректным JWT",
                response,
                {200},
            )
        )
    else:
        results.append(
            CheckResult(
                module="authentication",
                name="Запрос с корректным JWT",
                verdict=Verdict.SKIP,
                expected="HTTP 200",
                actual="Не удалось получить JWT",
            )
        )

    return results


def get_token_expiration(token):
    payload = token.split(".")[1]

    payload += "=" * (-len(payload) % 4)

    decoded = base64.urlsafe_b64decode(payload)

    claims = json.loads(decoded)

    return float(claims["exp"])


def check_expired_token(
    transport,
    login=None,
    password=None,
    max_wait=30
):
    results = []

    def result(name, verdict, expected, actual):
        return CheckResult(
            module="authentication",
            name=name,
            verdict=verdict,
            expected=expected,
            actual=actual,
            duration_ms=0.0,
            recommendation=(
                "Проверить контроль срока действия JWT"
            )
        )

    if not login or not password:
        return [
            result(
                "Проверка просроченного JWT",
                Verdict.SKIP,
                "Корректные учётные данные",
                "Учётные данные не переданы"
            )
        ]

    try:
        response = transport.request(
            "task",
            "POST",
            "/auth/login",
            json={
                "login": login,
                "password": password
            }
        )

        if response.status_code != 200:
            return [
                make_result(
                    "Получение JWT для эксперимента",
                    response,
                    {200}
                )
            ]

        token = response.data.get("access_token")

        if not isinstance(token, str) or not token:
            return [
                result(
                    "Получение JWT для эксперимента",
                    Verdict.FAIL,
                    "Наличие JWT",
                    "JWT отсутствует"
                )
            ]

        expiration = get_token_expiration(token)

        remaining = expiration - time()

        if remaining <= 0:
            return [
                result(
                    "Срок действия полученного JWT",
                    Verdict.FAIL,
                    "Действующий JWT",
                    "Получен уже просроченный JWT"
                )
            ]

        if remaining + 1 > max_wait:
            return [
                result(
                    "Проверка просроченного JWT",
                    Verdict.SKIP,
                    f"Ожидание не более {max_wait} с",
                    f"Осталось {remaining:.2f} с"
                )
            ]

        response = transport.request(
            "task",
            "GET",
            "/auth/me",
            token=token
        )

        before = make_result(
            "JWT до истечения срока действия",
            response,
            {200}
        )

        results.append(before)

        if before.verdict != Verdict.PASS:
            return results

        wait_seconds = max(
            0,
            expiration - time() + 1
        )

        sleep(wait_seconds)

        protected_routes = [
            ("task", "/auth/me"),
            ("task", "/tasks"),
            ("task", "/departments"),
            ("task", "/employees"),
            ("notification", "/notifications"),
            ("audit", "/audit"),
        ]

        for service, path in protected_routes:
            response = transport.request(
                service,
                "GET",
                path,
                token=token
            )

            results.append(
                make_result(
                    f"{service}: {path} с просроченным JWT",
                    response,
                    {401}
                )
            )

    except Exception as error:
        results.append(
            result(
                "Проверка просроченного JWT",
                Verdict.ERROR,
                "Успешное выполнение эксперимента",
                type(error).__name__
            )
        )

    return results