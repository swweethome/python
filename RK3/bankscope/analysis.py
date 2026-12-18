from dataclasses import dataclass, asdict
from enum import StrEnum
from math import ceil
from statistics import median


class Verdict(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    ERROR = "ERROR"
    SKIP = "SKIP"
    POLICY_FAIL = "POLICY_FAIL"


@dataclass
class CheckResult:
    module: str
    name: str
    verdict: Verdict
    expected: str
    actual: str
    duration_ms: float = 0.0
    recommendation: str = ""

    def to_dict(self):
        return asdict(self)


def classify(
    status_code,
    expected_codes,
    network_error=False,
    skipped=False,
    policy=False,
):
    if skipped:
        return Verdict.SKIP

    if network_error or status_code is None:
        return Verdict.ERROR

    if status_code in expected_codes:
        return Verdict.PASS

    if policy and 200 <= status_code < 300:
        return Verdict.POLICY_FAIL

    return Verdict.FAIL


def percentile95(values):
    if not values:
        raise ValueError("Нет измерений")

    ordered = sorted(values)
    position = ceil(0.95 * len(ordered))

    return ordered[position - 1]


def latency_statistics(values):
    if not values:
        raise ValueError("Нет измерений")

    return {
        "count": len(values),
        "min_ms": round(min(values), 3),
        "max_ms": round(max(values), 3),
        "median_ms": round(median(values), 3),
        "p95_ms": round(percentile95(values), 3),
    }


def summarize(results):
    summary = {verdict.value: 0 for verdict in Verdict}

    for result in results:
        summary[result.verdict.value] += 1

    summary["total"] = len(results)

    return summary