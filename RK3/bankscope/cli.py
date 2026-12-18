import argparse
from getpass import getpass

from bankscope.config import Config
from bankscope.transport import HttpTransport
from bankscope.analysis import CheckResult, Verdict
from bankscope.reports import generate_reports

from bankscope.scenarios import (
    availability,
    authentication,
    authorization,
    validation,
    business_logic,
    integrity,
    concurrency,
    consistency,
    performance,
    access_policy
)


MODULES = {
    "availability": availability.run,
    "authentication": authentication.run,
    "authorization": authorization.run,
    "validation": validation.run,
    "business_logic": business_logic.run,
    "integrity": integrity.run,
    "concurrency": concurrency.run,
    "consistency": consistency.run,
    "performance": performance.run,
    "access_policy": access_policy.run
}


def build_parser():
    defaults = Config()

    parser = argparse.ArgumentParser(
        prog="BankScope",
        description="Внешний аудит банковских микросервисов"
    )

    parser.add_argument(
        "--task-url",
        default=defaults.task_url
    )

    parser.add_argument(
        "--notification-url",
        default=defaults.notification_url
    )

    parser.add_argument(
        "--audit-url",
        default=defaults.audit_url
    )

    parser.add_argument(
        "--timeout",
        type=float,
        default=defaults.timeout
    )

    parser.add_argument(
        "--parallelism",
        type=int,
        default=defaults.parallelism
    )

    parser.add_argument(
        "--profile",
        choices=["safe", "full"],
        default="safe"
    )

    parser.add_argument(
        "--confirm-disposable-db",
        action="store_true"
    )

    parser.add_argument(
        "--module",
        choices=["all", *MODULES.keys()],
        default="all"
    )

    parser.add_argument(
        "--login",
        default="admin"
    )

    parser.add_argument(
        "--output-dir",
        default="reports"
    )

    return parser


def execute_module(
    module_name,
    transport,
    config,
    login=None,
    password=None
):
    runner = MODULES[module_name]

    try:
        if module_name == "availability":
            return runner(transport)

        if module_name == "authentication":
            return runner(
                transport,
                login=login,
                password=password
            )

        return runner(
            transport,
            login=login,
            password=password,
            config=config
        )

    except Exception as error:
        return [
            CheckResult(
                module=module_name,
                name="Выполнение сценария",
                verdict=Verdict.ERROR,
                expected="Успешное выполнение",
                actual=type(error).__name__,
                duration_ms=0.0,
                recommendation="Проверить работу модуля"
            )
        ]


def print_summary(results):
    print("\n" + "=" * 60)
    print("ИТОГИ АУДИТА")
    print("=" * 60)

    for verdict in Verdict:
        count = sum(
            result.verdict == verdict
            for result in results
        )

        print(f"{verdict.value}: {count}")

    print(f"\nВсего проверок: {len(results)}")


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.timeout <= 0:
        parser.error("Тайм-аут должен быть больше нуля")

    if args.parallelism <= 0:
        parser.error(
            "Количество параллельных запросов должно быть больше нуля"
        )

    config = Config(
        task_url=args.task_url,
        notification_url=args.notification_url,
        audit_url=args.audit_url,
        timeout=args.timeout,
        parallelism=args.parallelism,
        profile=args.profile,
        confirm_disposable_db=args.confirm_disposable_db
    )

    print("=" * 60)
    print("BankScope — внешний аудит микросервисов")
    print("=" * 60)

    print(f"Task Service: {config.task_url}")
    print(f"Notification Service: {config.notification_url}")
    print(f"Audit Service: {config.audit_url}")
    print(f"Профиль: {config.profile}")
    print(f"Тайм-аут: {config.timeout} сек.")
    print(f"Параллельность: {config.parallelism}")

    print(
        "Изменение данных: "
        + (
            "разрешено"
            if config.mutations_allowed
            else "запрещено"
        )
    )

    selected_modules = (
        list(MODULES)
        if args.module == "all"
        else [args.module]
    )

    password = None

    if any(
        name in ("authentication", "performance")
        or (
            name != "availability"
            and config.mutations_allowed
        )
        for name in selected_modules
    ):
        password = getpass("Пароль пользователя: ")

    results = []
    transport = HttpTransport(config)

    try:
        for module_name in selected_modules:
            print("\n" + "-" * 60)
            print(f"Модуль: {module_name}")
            print("-" * 60)

            module_results = execute_module(
                module_name,
                transport,
                config,
                login=args.login,
                password=password
            )

            results.extend(module_results)

            for result in module_results:
                print(
                    f"[{result.verdict.value}] "
                    f"{result.name}"
                )

    finally:
        transport.close()

    print_summary(results)

    json_path, html_path = generate_reports(
        results,
        args.output_dir
    )

    print("\nОтчёты сохранены:")
    print(f"JSON: {json_path}")
    print(f"HTML: {html_path}")