from getpass import getpass

from bankscope.config import Config
from bankscope.transport import HttpTransport
from bankscope.analysis import Verdict
from bankscope.reports import generate_reports
from bankscope.scenarios.authentication import check_expired_token


def main():
    config = Config()

    transport = HttpTransport(config)

    login = "admin"
    password = getpass("Пароль администратора: ")

    print("=" * 60)
    print("BankScope: проверка просроченного JWT")
    print("=" * 60)

    try:
        results = check_expired_token(
            transport,
            login=login,
            password=password,
            max_wait=30
        )
    finally:
        transport.close()

    for result in results:
        print(
            f"[{result.verdict.value}] "
            f"{result.name}: {result.actual}"
        )

    print()
    print("=" * 60)
    print("ИТОГИ ЭКСПЕРИМЕНТА")
    print("=" * 60)

    for verdict in Verdict:
        count = sum(
            result.verdict == verdict
            for result in results
        )

        print(f"{verdict.value}: {count}")

    print(f"\nВсего проверок: {len(results)}")

    json_path, html_path = generate_reports(
        results,
        "reports/expired_jwt"
    )

    print(f"\nJSON: {json_path}")
    print(f"HTML: {html_path}")


if __name__ == "__main__":
    main()