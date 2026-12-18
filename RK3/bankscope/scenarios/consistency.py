from time import monotonic, sleep

from bankscope.analysis import CheckResult, Verdict
from bankscope.scenarios.fixtures import Fixtures


def has_duplicates(events):
    event_ids = [
        event["event_id"]
        for event in events
    ]

    return len(event_ids) != len(set(event_ids))


def poll_events(fetch, minimum=1, timeout=10):
    deadline = monotonic() + timeout

    while True:
        events = fetch()

        if len(events) >= minimum:
            return events

        remaining = deadline - monotonic()

        if remaining <= 0:
            return events

        sleep(min(0.5, remaining))


def make_check(
    name,
    verdict,
    expected,
    actual,
    recommendation=""
):
    return CheckResult(
        module="consistency",
        name=name,
        verdict=verdict,
        expected=expected,
        actual=actual,
        duration_ms=0.0,
        recommendation=recommendation
    )


def run(
    transport,
    login=None,
    password=None,
    config=None
):
    results = []

    if config is None or not config.mutations_allowed:
        return [
            make_check(
                "Разрешение тестирования согласованности",
                Verdict.SKIP,
                "Полный режим и подтверждение тестовой БД",
                "Изменение данных не разрешено"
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

        task = fixtures.create_task(
            admin_token,
            department["id"]
        )

        task_id = task["id"]

        def fetch_notifications():
            response = transport.request(
                "notification",
                "GET",
                "/notifications",
                token=admin_token
            )

            if response.status_code != 200:
                raise RuntimeError(
                    "Notification Service unavailable"
                )

            return [
                event
                for event in response.data
                if event.get("task_id") == task_id
            ]

        def fetch_audit():
            response = transport.request(
                "audit",
                "GET",
                "/audit",
                token=admin_token,
                params={"task_id": task_id}
            )

            if response.status_code != 200:
                raise RuntimeError(
                    "Audit Service unavailable"
                )

            return [
                event
                for event in response.data
                if event.get("task_id") == task_id
            ]

        notifications_before = poll_events(
            fetch_notifications,
            minimum=1,
            timeout=10
        )

        audit_before = poll_events(
            fetch_audit,
            minimum=1,
            timeout=10
        )

        for service_name, events in [
            ("Notification", notifications_before),
            ("Audit", audit_before)
        ]:
            results.append(
                make_check(
                    f"{service_name}: событие создания задачи",
                    Verdict.PASS if events else Verdict.FAIL,
                    "Не менее одного события",
                    f"Получено событий: {len(events)}",
                    "" if events else
                    "Проверить доставку событий"
                )
            )

        response = transport.request(
            "task",
            "POST",
            f"/tasks/{task_id}/status",
            token=employee["token"],
            json={
                "status": "in_progress"
            }
        )

        if response.status_code != 200:
            results.append(
                make_check(
                    "Изменение статуса задачи",
                    Verdict.ERROR,
                    "HTTP 200",
                    str(response.status_code)
                )
            )

            return results

        notifications_after = poll_events(
            fetch_notifications,
            minimum=len(notifications_before) + 1,
            timeout=10
        )

        audit_after = poll_events(
            fetch_audit,
            minimum=len(audit_before) + 1,
            timeout=10
        )

        for service_name, before, after in [
            (
                "Notification",
                notifications_before,
                notifications_after
            ),
            (
                "Audit",
                audit_before,
                audit_after
            )
        ]:
            previous_ids = {
                event["event_id"]
                for event in before
            }

            current_ids = {
                event["event_id"]
                for event in after
            }

            new_ids = current_ids - previous_ids

            results.append(
                make_check(
                    f"{service_name}: новое событие",
                    Verdict.PASS if new_ids else Verdict.FAIL,
                    "Появилось новое событие",
                    f"Новых событий: {len(new_ids)}",
                    "" if new_ids else
                    "Проверить межсервисную доставку"
                )
            )

            duplicates = has_duplicates(after)

            results.append(
                make_check(
                    f"{service_name}: отсутствие дубликатов",
                    Verdict.FAIL if duplicates else Verdict.PASS,
                    "Уникальные event_id",
                    (
                        "Обнаружены дубликаты"
                        if duplicates
                        else "Дубликаты отсутствуют"
                    ),
                    (
                        "Проверить идемпотентность обработки"
                        if duplicates
                        else ""
                    )
                )
            )

            preserved = previous_ids.issubset(current_ids)

            results.append(
                make_check(
                    f"{service_name}: сохранность событий",
                    Verdict.PASS if preserved else Verdict.FAIL,
                    "Предыдущие события сохранены",
                    (
                        "События сохранены"
                        if preserved
                        else "Обнаружена потеря событий"
                    )
                )
            )

        audit_snapshot = {
            event["event_id"]: event
            for event in audit_after
        }

        paths = ["/audit"]

        if audit_after:
            event_id = audit_after[0]["id"]
            paths.append(f"/audit/{event_id}")

        for path in paths:
            for method in ["PUT", "PATCH", "DELETE"]:
                response = transport.request(
                    "audit",
                    method,
                    path,
                    token=admin_token
                )

                code = response.status_code

                if code is None:
                    verdict = Verdict.ERROR
                elif code in (403, 404, 405):
                    verdict = Verdict.PASS
                else:
                    verdict = Verdict.FAIL

                results.append(
                    make_check(
                        f"Неизменяемость аудита: {method} {path}",
                        verdict,
                        "HTTP 403, 404 или 405",
                        f"HTTP {code}",
                        "" if verdict == Verdict.PASS else
                        "Проверить защиту журнала аудита"
                    )
                )

        final_audit = fetch_audit()

        final_snapshot = {
            event["event_id"]: event
            for event in final_audit
        }

        unchanged = all(
            final_snapshot.get(event_id) == event
            for event_id, event in audit_snapshot.items()
        )

        results.append(
            make_check(
                "Целостность журнала аудита",
                Verdict.PASS if unchanged else Verdict.FAIL,
                "Записи аудита не изменились",
                (
                    "Записи сохранены"
                    if unchanged
                    else "Записи изменены или удалены"
                ),
                "" if unchanged else
                "Обеспечить неизменяемость журнала"
            )
        )

    except Exception as error:
        results.append(
            make_check(
                "Выполнение проверки согласованности",
                Verdict.ERROR,
                "Сценарий выполнен без исключений",
                type(error).__name__
            )
        )

    return results