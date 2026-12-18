from math import ceil
from statistics import median, mean
from time import perf_counter

from bankscope.analysis import CheckResult, Verdict


MODULE = "performance"

REQUEST_COUNT = 50


def percentile95(values):
    if not values:
        raise ValueError("Empty measurement list")

    ordered = sorted(values)

    index = ceil(0.95 * len(ordered)) - 1

    return ordered[index]


def calculate_statistics(values):
    if not values:
        raise ValueError("Empty measurement list")

    return {
        "count": len(values),
        "min": round(min(values), 2),
        "max": round(max(values), 2),
        "mean": round(mean(values), 2),
        "median": round(median(values), 2),
        "p95": round(percentile95(values), 2)
    }


def run(transport, login=None, password=None, config=None):
    results = []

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

        token = auth.data["access_token"]

        routes = [
            ("task", "/health", None),
            ("task", "/tasks", token),
            ("notification", "/notifications", token),
            ("audit", "/audit", token)
        ]

        for service, path, access_token in routes:

            durations = []
            failed = 0
            errors = 0

            for _ in range(REQUEST_COUNT):
                started = perf_counter()

                try:
                    response = transport.request(
                        service,
                        "GET",
                        path,
                        token=access_token
                    )

                    duration = (
                        perf_counter() - started
                    ) * 1000

                    if response.status_code == 200:
                        durations.append(duration)
                    else:
                        failed += 1

                except Exception:
                    errors += 1

            stats = (
                calculate_statistics(durations)
                if durations else {}
            )

            if failed:
                verdict = Verdict.FAIL
            elif errors:
                verdict = Verdict.ERROR
            else:
                verdict = Verdict.PASS

            actual = (
                f"Requests={REQUEST_COUNT}; "
                f"Successful={len(durations)}; "
                f"Failed={failed}; "
                f"Errors={errors}"
            )

            if stats:
                actual += (
                    f"; Min={stats['min']} ms"
                    f"; Max={stats['max']} ms"
                    f"; Mean={stats['mean']} ms"
                    f"; Median={stats['median']} ms"
                    f"; P95={stats['p95']} ms"
                )

            results.append(
                CheckResult(
                    module=MODULE,
                    name=f"{service}: GET {path}",
                    verdict=verdict,
                    expected="50 successful HTTP 200 responses",
                    actual=actual,
                    duration_ms=stats.get("mean", 0),
                    recommendation=(
                        "Investigate failed requests"
                        if failed or errors else ""
                    )
                )
            )

    except Exception as exc:
        results.append(
            CheckResult(
                module=MODULE,
                name="Performance execution",
                verdict=Verdict.ERROR,
                expected="Scenario completed",
                actual=type(exc).__name__,
                duration_ms=0,
                recommendation="Check API availability"
            )
        )

    return results