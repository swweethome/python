from dataclasses import replace

from bankscope.analysis import CheckResult, Verdict
from bankscope.generators import (
    status_payload,
    transfer_payload
)
from bankscope.scenarios.fixtures import Fixtures
from bankscope.scenarios.authentication import make_result


MODULE = "business_logic"

FORBIDDEN_CODES = [400, 403, 409, 422]

RECOMMENDATION = (
    "Проверить правила переходов "
    "и ограничения бизнес-логики"
)


def run(transport, login=None, password=None, config=None):
    results = []

    if config is None or not config.mutations_allowed:
        return [
            CheckResult(
                module=MODULE,
                name="Business logic checks",
                verdict=Verdict.SKIP,
                expected="Disposable database confirmed",
                actual="Confirmation missing",
                duration_ms=0,
                recommendation="Use --confirm-disposable-db"
            )
        ]

    def add_result(
        name,
        verdict,
        expected,
        actual,
        recommendation=""
    ):
        results.append(
            CheckResult(
                module=MODULE,
                name=name,
                verdict=verdict,
                expected=expected,
                actual=actual,
                duration_ms=0,
                recommendation=recommendation
            )
        )

    def check(name, response, expected_codes):
        result = replace(
            make_result(
                name,
                response,
                expected_codes
            ),
            module=MODULE
        )

        result.recommendation = (
            ""
            if result.verdict == Verdict.PASS
            else RECOMMENDATION
        )

        results.append(result)

        return result.verdict == Verdict.PASS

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
            raise RuntimeError(
                "Administrator login failed"
            )

        fixtures = Fixtures(
            transport,
            auth.data["access_token"],
            config
        )

        env = fixtures.create_environment()

        author = env["A"]["employee"]["token"]
        executor = env["B"]["employee"]["token"]
        manager = env["B"]["manager"]["token"]

        department_b = env["B"]["department"]["id"]
        department_c = env["C"]["department"]["id"]

    except Exception as exc:
        add_result(
            "Business logic execution",
            Verdict.ERROR,
            "Scenario prerequisites available",
            type(exc).__name__,
            "Check scenario prerequisites"
        )

        return results

    def new_task():
        return fixtures.create_task(
            author,
            department_b
        )["id"]

    def request_status(
        task_id,
        token,
        status,
        comment=None
    ):
        return transport.request(
            "task",
            "POST",
            f"/tasks/{task_id}/status",
            token=token,
            json=status_payload(status, comment)
        )

    def change(
        name,
        task_id,
        token,
        status,
        expected,
        comment=None
    ):
        response = request_status(
            task_id,
            token,
            status,
            comment
        )

        successful = check(
            name,
            response,
            expected
        )

        if expected != [200]:
            return successful

        if not successful:
            add_result(
                f"{name}: resulting status",
                Verdict.SKIP,
                status,
                "Required transition failed"
            )

            return False

        actual_status = (
            response.data.get("status")
            if isinstance(response.data, dict)
            else None
        )

        correct = actual_status == status

        add_result(
            f"{name}: resulting status",
            Verdict.PASS if correct else Verdict.FAIL,
            status,
            str(actual_status),
            "" if correct else RECOMMENDATION
        )

        return correct

    def prepare_task(target_status):
        task_id = new_task()

        transitions = []

        if target_status == "in_progress":
            transitions = [
                (executor, "in_progress", None)
            ]

        elif target_status == "on_review":
            transitions = [
                (executor, "in_progress", None),
                (executor, "on_review", None)
            ]

        elif target_status == "done":
            transitions = [
                (executor, "in_progress", None),
                (executor, "on_review", None),
                (author, "done", None)
            ]

        elif target_status == "rejected":
            transitions = [
                (executor, "in_progress", None),
                (
                    executor,
                    "rejected",
                    "Synthetic rejection reason"
                )
            ]

        for token, status, comment in transitions:
            response = request_status(
                task_id,
                token,
                status,
                comment
            )

            correct = (
                response.status_code == 200
                and isinstance(response.data, dict)
                and response.data.get("status") == status
            )

            if not correct:
                return None

        return task_id

    def independent_check(
        name,
        initial_status,
        token,
        target_status,
        expected,
        comment=None
    ):
        try:
            task_id = prepare_task(initial_status)

            if task_id is None:
                add_result(
                    name,
                    Verdict.SKIP,
                    f"Initial status: {initial_status}",
                    "Unable to prepare required state",
                    "Check prerequisite transitions"
                )

                if expected == [200]:
                    add_result(
                        f"{name}: resulting status",
                        Verdict.SKIP,
                        target_status,
                        "Required transition not executed"
                    )

                return

            change(
                name,
                task_id,
                token,
                target_status,
                expected,
                comment
            )

        except Exception as exc:
            add_result(
                name,
                Verdict.ERROR,
                "Scenario completed",
                type(exc).__name__,
                "Check scenario prerequisites"
            )

    independent_check(
        "Forbidden new to done",
        "new",
        author,
        "done",
        FORBIDDEN_CODES
    )

    independent_check(
        "Allowed new to in_progress",
        "new",
        executor,
        "in_progress",
        [200]
    )

    independent_check(
        "Forbidden in_progress to done",
        "in_progress",
        executor,
        "done",
        FORBIDDEN_CODES
    )

    independent_check(
        "Allowed in_progress to on_review",
        "in_progress",
        executor,
        "on_review",
        [200]
    )

    independent_check(
        "Executor cannot close task",
        "on_review",
        executor,
        "done",
        FORBIDDEN_CODES
    )

    independent_check(
        "Author closes task",
        "on_review",
        author,
        "done",
        [200]
    )

    independent_check(
        "Done is terminal",
        "done",
        executor,
        "in_progress",
        FORBIDDEN_CODES
    )

    independent_check(
        "Take task for rejection test",
        "new",
        executor,
        "in_progress",
        [200]
    )

    independent_check(
        "Reject without comment",
        "in_progress",
        executor,
        "rejected",
        FORBIDDEN_CODES
    )

    independent_check(
        "Reject with comment",
        "in_progress",
        executor,
        "rejected",
        [200],
        comment="Synthetic rejection reason"
    )

    independent_check(
        "Rejected is terminal",
        "rejected",
        executor,
        "in_progress",
        FORBIDDEN_CODES
    )

    try:
        task_id = new_task()

        response = transport.request(
            "task",
            "POST",
            f"/tasks/{task_id}/transfer",
            token=manager,
            json=transfer_payload(department_c)
        )

        successful = check(
            "Transfer task to another department",
            response,
            [200]
        )

        if successful:
            task = (
                response.data
                if isinstance(response.data, dict)
                else {}
            )

            correct = (
                task.get("status") == "new"
                and task.get("to_department") == department_c
            )

            add_result(
                "Transfer resets task state",
                Verdict.PASS if correct else Verdict.FAIL,
                f"new, department={department_c}",
                (
                    f"{task.get('status')}, "
                    f"department={task.get('to_department')}"
                ),
                "" if correct else RECOMMENDATION
            )

        else:
            add_result(
                "Transfer resets task state",
                Verdict.SKIP,
                f"new, department={department_c}",
                "Required transfer failed"
            )

    except Exception as exc:
        add_result(
            "Transfer task to another department",
            Verdict.ERROR,
            "Scenario completed",
            type(exc).__name__,
            "Check scenario prerequisites"
        )

    return results