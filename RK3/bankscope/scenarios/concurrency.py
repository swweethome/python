from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from time import monotonic, sleep

from bankscope.analysis import CheckResult, Verdict
from bankscope.scenarios.fixtures import Fixtures


ROUNDS = 20
WORKERS = 5
AUDIT_TIMEOUT = 5
POLL_INTERVAL = 0.5


def valid_race_result(codes):
    return (
        len(codes) == WORKERS
        and codes.count(200) == 1
        and sum(
            isinstance(code, int) and 400 <= code < 500
            for code in codes
        ) == WORKERS - 1
    )


def make_check(
    name,
    verdict,
    expected,
    actual,
    recommendation=""
):
    return CheckResult(
        module="concurrency",
        name=name,
        verdict=verdict,
        expected=expected,
        actual=actual,
        duration_ms=0.0,
        recommendation=recommendation
    )


def get_status_events(events, task_id):
    return [
        event
        for event in events
        if event.get("task_id") == task_id
        and event.get("action") == "status_changed"
    ]


def valid_audit_event(events, winners):
    if len(events) != 1 or len(winners) != 1:
        return False

    event = events[0]

    old_value = event.get("old_value")
    new_value = event.get("new_value")

    if not isinstance(old_value, dict):
        return False

    if not isinstance(new_value, dict):
        return False

    return (
        old_value.get("status") == "new"
        and new_value.get("status") == "in_progress"
        and new_value.get("assignee") == winners[0]
    )


def poll_audit_events(
    transport,
    admin_token,
    task_id,
    timeout=AUDIT_TIMEOUT
):
    deadline = monotonic() + timeout

    while True:
        response = transport.request(
            "audit",
            "GET",
            "/audit",
            token=admin_token,
            params={"task_id": task_id}
        )

        if response.status_code != 200:
            raise RuntimeError(
                "Не удалось получить события аудита"
            )

        if not isinstance(response.data, list):
            raise RuntimeError(
                "Некорректный формат событий аудита"
            )

        events = get_status_events(
            response.data,
            task_id
        )

        remaining = deadline - monotonic()

        if len(events) > 1 or remaining <= 0:
            return events

        sleep(min(POLL_INTERVAL, remaining))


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
                "Разрешение конкурентного тестирования",
                Verdict.SKIP,
                "Полный режим и подтверждение тестовой БД",
                "Изменение данных не разрешено"
            )
        ]

    if config.parallelism < WORKERS:
        return [
            make_check(
                "Проверка лимита параллельности",
                Verdict.SKIP,
                f"Не менее {WORKERS} параллельных запросов",
                str(config.parallelism)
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

        employees = [
            fixtures.create_employee(department["id"])
            for _ in range(WORKERS)
        ]

        failed_rounds = 0
        completed_rounds = 0
        error_rounds = 0
        successful_rounds = 0

        for round_number in range(1, ROUNDS + 1):
            round_failed = False
            round_error = False

            task = fixtures.create_task(
                admin_token,
                department["id"]
            )

            task_id = task["id"]

            barrier = Barrier(WORKERS)

            def take_task(employee):
                barrier.wait(timeout=config.timeout)

                response = transport.request(
                    "task",
                    "POST",
                    f"/tasks/{task_id}/status",
                    token=employee["token"],
                    json={
                        "status": "in_progress"
                    }
                )

                return employee["id"], response.status_code

            with ThreadPoolExecutor(
                max_workers=WORKERS
            ) as executor:
                responses = list(
                    executor.map(take_task, employees)
                )

            codes = [
                code for _, code in responses
            ]

            winners = [
                employee_id
                for employee_id, code in responses
                if code == 200
            ]

            if any(code is None for code in codes):
                round_error = True

                results.append(
                    make_check(
                        f"Раунд {round_number}: HTTP-ответы",
                        Verdict.ERROR,
                        "Получены все HTTP-ответы",
                        str(codes)
                    )
                )

                if (
                    codes.count(200) > 1
                    or any(
                        isinstance(code, int)
                        and code >= 500
                        for code in codes
                    )
                ):
                    round_failed = True

                    results.append(
                        make_check(
                            f"Раунд {round_number}: нарушение",
                            Verdict.FAIL,
                            "Не более одного HTTP 200, без 5xx",
                            str(codes)
                        )
                    )

            else:
                race_ok = valid_race_result(codes)

                if not race_ok:
                    round_failed = True

                results.append(
                    make_check(
                        f"Раунд {round_number}: конкурентный захват",
                        Verdict.PASS if race_ok else Verdict.FAIL,
                        "Один HTTP 200, остальные HTTP 4xx",
                        str(codes),
                        "" if race_ok else
                        "Проверить атомарность захвата задачи"
                    )
                )

            final_response = transport.request(
                "task",
                "GET",
                f"/tasks/{task_id}",
                token=admin_token
            )

            if (
                final_response.status_code != 200
                or not isinstance(final_response.data, dict)
            ):
                round_error = True

                results.append(
                    make_check(
                        f"Раунд {round_number}: итоговое состояние",
                        Verdict.ERROR,
                        "HTTP 200 и данные задачи",
                        str(final_response.status_code)
                    )
                )

            else:
                final_task = final_response.data

                state_ok = (
                    final_task.get("status") == "in_progress"
                    and len(winners) == 1
                    and final_task.get("assignee") == winners[0]
                )

                if any(code is None for code in codes):
                    state_verdict = Verdict.ERROR

                elif state_ok:
                    state_verdict = Verdict.PASS

                else:
                    state_verdict = Verdict.FAIL
                    round_failed = True

                results.append(
                    make_check(
                        f"Раунд {round_number}: итоговое состояние",
                        state_verdict,
                        "in_progress, исполнитель — победитель",
                        (
                            f"status={final_task.get('status')}, "
                            f"assignee={final_task.get('assignee')}, "
                            f"winners={winners}"
                        ),
                        "" if state_ok else
                        "Проверить целостность состояния задачи"
                    )
                )

            try:
                events = poll_audit_events(
                    transport,
                    admin_token,
                    task_id
                )

                audit_ok = valid_audit_event(
                    events,
                    winners
                )

                if len(events) > 1:
                    audit_verdict = Verdict.FAIL
                    round_failed = True

                elif any(code is None for code in codes):
                    audit_verdict = Verdict.ERROR

                elif audit_ok:
                    audit_verdict = Verdict.PASS

                else:
                    audit_verdict = Verdict.FAIL
                    round_failed = True

                results.append(
                    make_check(
                        f"Раунд {round_number}: события аудита",
                        audit_verdict,
                        "Одно событие new -> in_progress",
                        (
                            f"Событий status_changed: {len(events)}; "
                            f"Соответствие перехода и исполнителя: "
                            f"{audit_ok}"
                        ),
                        "" if audit_ok else
                        "Проверить формирование событий аудита"
                    )
                )

            except Exception as error:
                round_error = True

                results.append(
                    make_check(
                        f"Раунд {round_number}: события аудита",
                        Verdict.ERROR,
                        "Доступный журнал аудита",
                        type(error).__name__
                    )
                )

            if not round_error:
                completed_rounds += 1

            if round_failed:
                failed_rounds += 1

            if round_error:
                error_rounds += 1

            if not round_failed and not round_error:
                successful_rounds += 1

        failure_rate = failed_rounds / ROUNDS * 100

        unsuccessful_rate = (
            (ROUNDS - successful_rounds)
            / ROUNDS * 100
        )

        if failed_rounds:
            summary_verdict = Verdict.FAIL

        elif error_rounds or completed_rounds != ROUNDS:
            summary_verdict = Verdict.ERROR

        else:
            summary_verdict = Verdict.PASS

        results.append(
            make_check(
                "Итоги конкурентного тестирования",
                summary_verdict,
                f"{ROUNDS} успешных раундов без нарушений",
                (
                    f"Завершено: {completed_rounds}/{ROUNDS}; "
                    f"Успешных: {successful_rounds}; "
                    f"Нарушений: {failed_rounds}; "
                    f"Ошибок: {error_rounds}; "
                    f"Доля нарушений: {failure_rate:.2f}%; "
                    f"Доля неуспешных: {unsuccessful_rate:.2f}%"
                )
            )
        )

    except Exception as error:
        results.append(
            make_check(
                "Выполнение конкурентного тестирования",
                Verdict.ERROR,
                "Сценарий выполнен без исключений",
                type(error).__name__
            )
        )

    return results