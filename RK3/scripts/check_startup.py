from concurrent.futures import ThreadPoolExecutor
from time import monotonic, sleep

from bankscope.config import Config
from bankscope.transport import HttpTransport
from bankscope.analysis import Verdict
from bankscope.reports import generate_reports
from bankscope.scenarios.availability import run
from bankscope.scenarios.consistency import make_check


SERVICES = [
    "task",
    "notification",
    "audit"
]

STARTUP_TIMEOUT = 60
POLL_INTERVAL = 0.25


def wait_for_service(transport, service, started):
    attempts = 0

    while monotonic() - started < STARTUP_TIMEOUT:
        attempts += 1

        response = transport.request(
            service,
            "GET",
            "/health"
        )

        elapsed = monotonic() - started

        if response.status_code == 200:
            result = make_check(
                f"{service}: время готовности",
                Verdict.PASS,
                f"HTTP 200 за {STARTUP_TIMEOUT} с",
                (
                    f"Готовность через {elapsed:.3f} с; "
                    f"Попыток: {attempts}"
                )
            )

            result.module = "availability"
            result.duration_ms = round(elapsed * 1000, 2)

            return result

        sleep(POLL_INTERVAL)

    result = make_check(
        f"{service}: время готовности",
        Verdict.FAIL,
        f"HTTP 200 за {STARTUP_TIMEOUT} с",
        (
            "Сервис не достиг готовности "
            f"за установленное время; "
            f"Попыток: {attempts}"
        )
    )

    result.module = "availability"
    result.duration_ms = round(
        (monotonic() - started) * 1000, 2
    )

    return result


def main():
    transport = HttpTransport(Config())

    try:
        print("BankScope: измерение времени запуска")
        print()

        print("Во втором терминале останови стенд:")
        print("docker compose -p rk3-stand stop")

        input("После остановки нажми Enter...")

        for service in SERVICES:
            response = transport.request(
                service,
                "GET",
                "/health"
            )

            if response.status_code is not None:
                print(
                    f"Сервис {service} всё ещё отвечает. "
                    "Эксперимент отменён."
                )
                return

        print()
        print("Подготовь во втором терминале команду:")
        print("docker compose -p rk3-stand start")
        print()
        print("Нажми Enter здесь и сразу запусти стенд.")

        input("Начать измерение...")

        started = monotonic()

        with ThreadPoolExecutor(
            max_workers=len(SERVICES)
        ) as executor:

            futures = [
                executor.submit(
                    wait_for_service,
                    transport,
                    service,
                    started
                )
                for service in SERVICES
            ]

            results = [
                future.result()
                for future in futures
            ]

        print()
        print("ВРЕМЯ ГОТОВНОСТИ МИКРОСЕРВИСОВ")
        print("=" * 60)

        for result in results:
            print(
                f"[{result.verdict.value}] "
                f"{result.name}: {result.actual}"
            )

        results.extend(run(transport))

        print()
        print("ИТОГИ ПРОВЕРКИ")

        for verdict in Verdict:
            count = sum(
                result.verdict == verdict
                for result in results
            )

            print(f"{verdict.value}: {count}")

        print(f"Всего проверок: {len(results)}")

        json_path, html_path = generate_reports(
            results,
            "reports/startup"
        )

        print(f"\nJSON: {json_path}")
        print(f"HTML: {html_path}")

    finally:
        transport.close()


if __name__ == "__main__":
    main()