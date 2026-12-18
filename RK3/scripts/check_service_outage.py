import argparse

from getpass import getpass
from time import monotonic

from bankscope.config import Config
from bankscope.transport import HttpTransport
from bankscope.analysis import Verdict
from bankscope.reports import generate_reports
from bankscope.scenarios.fixtures import Fixtures
from bankscope.scenarios.consistency import (
    make_check,
    poll_events
)


def run_experiment(transport, config, service, password):
    results = []

    service_name = {
        "notification": "Notification Service",
        "audit": "Audit Service"
    }[service]

    route = {
        "notification": "/notifications",
        "audit": "/audit"
    }[service]

    if not config.mutations_allowed:
        return [
            make_check(
                "Разрешение эксперимента",
                Verdict.SKIP,
                "Подтверждение тестовой БД",
                "Изменение данных запрещено"
            )
        ]

    response = transport.request(
        "task",
        "POST",
        "/auth/login",
        json={
            "login": "admin",
            "password": password
        }
    )

    if response.status_code != 200:
        return [
            make_check(
                "Авторизация администратора",
                Verdict.ERROR,
                "HTTP 200",
                str(response.status_code)
            )
        ]

    admin_token = response.data["access_token"]

    fixtures = Fixtures(
        transport,
        admin_token,
        config
    )

    department = fixtures.create_department()

    employee = fixtures.create_employee(
        department["id"]
    )

    def check_health(target, name):
        response = transport.request(
            target,
            "GET",
            "/health"
        )

        result = make_check(
            name,
            (
                Verdict.PASS
                if response.status_code == 200
                else Verdict.ERROR
                if response.status_code is None
                else Verdict.FAIL
            ),
            "HTTP 200",
            f"HTTP {response.status_code}"
        )

        result.duration_ms = response.duration_ms

        results.append(result)

        return response.status_code == 200

    if not check_health(
        service,
        f"{service_name}: доступность до отключения"
    ):
        return results

    print()
    print(f"Останови {service_name} во втором терминале:")
    print(
        f"docker compose -p rk3-stand "
        f"stop {service}-service"
    )

    input("После остановки нажми Enter...")

    task_id = None
    status_changed = False

    try:
        response = transport.request(
            service,
            "GET",
            "/health"
        )

        unavailable = response.status_code is None

        results.append(
            make_check(
                f"{service_name}: подтверждение отключения",
                Verdict.PASS if unavailable else Verdict.ERROR,
                "Сервис недоступен",
                f"HTTP {response.status_code}"
            )
        )

        if unavailable:
            check_health(
                "task",
                "Task Service: доступность при отключении"
            )

            started = monotonic()

            response = transport.request(
                "task",
                "POST",
                "/tasks",
                token=admin_token,
                json={
                    "title": f"Outage test: {service}",
                    "description": (
                        "Synthetic service outage experiment"
                    ),
                    "to_department": department["id"],
                    "priority": "medium"
                }
            )

            elapsed = (monotonic() - started) * 1000

            created = (
                response.status_code == 201
                and isinstance(response.data, dict)
                and "id" in response.data
            )

            result = make_check(
                "Создание задачи при отключении сервиса",
                (
                    Verdict.PASS
                    if created
                    else Verdict.ERROR
                    if response.status_code is None
                    else Verdict.FAIL
                ),
                "HTTP 201 и ID задачи",
                f"HTTP {response.status_code}"
            )

            result.duration_ms = round(elapsed, 2)

            results.append(result)

            if created:
                task_id = response.data["id"]

                response = transport.request(
                    "task",
                    "POST",
                    f"/tasks/{task_id}/status",
                    token=employee["token"],
                    json={
                        "status": "in_progress"
                    }
                )

                status_changed = (
                    response.status_code == 200
                )

                result = make_check(
                    "Изменение статуса при отключении сервиса",
                    (
                        Verdict.PASS
                        if status_changed
                        else Verdict.ERROR
                        if response.status_code is None
                        else Verdict.FAIL
                    ),
                    "HTTP 200",
                    f"HTTP {response.status_code}"
                )

                result.duration_ms = response.duration_ms

                results.append(result)

                response = transport.request(
                    "task",
                    "GET",
                    f"/tasks/{task_id}",
                    token=admin_token
                )

                if (
                    response.status_code == 200
                    and isinstance(response.data, dict)
                ):
                    status = response.data.get("status")
                    assignee = response.data.get("assignee")

                    correct = (
                        status == "in_progress"
                        and assignee == employee["id"]
                    )

                    results.append(
                        make_check(
                            "Целостность задачи при отключении",
                            (
                                Verdict.PASS
                                if correct
                                else Verdict.FAIL
                            ),
                            "in_progress и корректный исполнитель",
                            (
                                f"status={status}; "
                                f"assignee={assignee}"
                            )
                        )
                    )

                else:
                    results.append(
                        make_check(
                            "Чтение задачи при отключении",
                            Verdict.ERROR,
                            "HTTP 200 и данные задачи",
                            f"HTTP {response.status_code}"
                        )
                    )

    except Exception as error:
        results.append(
            make_check(
                "Выполнение эксперимента",
                Verdict.ERROR,
                "Выполнение без исключений",
                type(error).__name__
            )
        )

    finally:
        print()
        print(f"Восстанови {service_name}:")
        print(
            f"docker compose -p rk3-stand "
            f"start {service}-service"
        )

        print("Дождись статуса healthy.")

        input("После восстановления нажми Enter...")

    restored = check_health(
        service,
        f"{service_name}: доступность после восстановления"
    )

    check_health(
        "task",
        "Task Service: доступность после восстановления"
    )

    if restored and task_id is not None:

        def fetch_events():
            response = transport.request(
                service,
                "GET",
                route,
                token=admin_token,
                params=(
                    {"task_id": task_id}
                    if service == "audit"
                    else None
                )
            )

            if (
                response.status_code != 200
                or not isinstance(response.data, list)
            ):
                raise RuntimeError(
                    "Events unavailable"
                )

            return [
                event
                for event in response.data
                if event.get("task_id") == task_id
            ]

        try:
            expected_count = (
                2 if status_changed else 1
            )

            events = poll_events(
                fetch_events,
                minimum=expected_count,
                timeout=10
            )

            event_types = [
                str(
                    event.get("action")
                    if service == "audit"
                    else event.get("event_type")
                )
                for event in events
            ]

            results.append(
                make_check(
                    "Наблюдение: доставка после восстановления",
                    Verdict.SKIP,
                    "Информационное наблюдение",
                    (
                        f"За 10 секунд получено событий: "
                        f"{len(events)}; "
                        f"Типы: {event_types}"
                    ),
                    "Повторная доставка не является "
                    "обязательным требованием"
                )
            )

        except Exception as error:
            results.append(
                make_check(
                    "Получение событий после восстановления",
                    Verdict.ERROR,
                    "Доступный журнал событий",
                    type(error).__name__
                )
            )

    return results


def main():
    parser = argparse.ArgumentParser(
        description="BankScope: service outage experiment"
    )

    parser.add_argument(
        "--service",
        required=True,
        choices=["notification", "audit"]
    )

    parser.add_argument(
        "--confirm-disposable-db",
        action="store_true"
    )

    args = parser.parse_args()

    if not args.confirm_disposable_db:
        parser.error(
            "Required: --confirm-disposable-db"
        )

    config = Config(
        profile="full",
        confirm_disposable_db=True
    )

    password = getpass("Пароль администратора: ")

    transport = HttpTransport(config)

    try:
        results = run_experiment(
            transport,
            config,
            args.service,
            password
        )

    except Exception as error:
        results = [
            make_check(
                "Подготовка эксперимента",
                Verdict.ERROR,
                "Успешная подготовка",
                type(error).__name__
            )
        ]

    finally:
        transport.close()

    print()
    print("=" * 60)
    print("РЕЗУЛЬТАТЫ ЭКСПЕРИМЕНТА")
    print("=" * 60)

    for result in results:
        print(
            f"[{result.verdict.value}] "
            f"{result.name}: {result.actual}"
        )

    print()

    for verdict in Verdict:
        count = sum(
            result.verdict == verdict
            for result in results
        )

        print(f"{verdict.value}: {count}")

    print(f"Всего проверок: {len(results)}")

    json_path, html_path = generate_reports(
        results,
        f"reports/outage_{args.service}"
    )

    print(f"\nJSON: {json_path}")
    print(f"HTML: {html_path}")


if __name__ == "__main__":
    main()