from dataclasses import asdict, replace

import pytest

from bankscope.analysis import CheckResult, Verdict


@pytest.mark.parametrize(
    "name",
    [
        "PASS",
        "FAIL",
        "ERROR",
        "SKIP",
        "POLICY_FAIL"
    ]
)
def test_verdict_values(name):
    assert Verdict[name].value == name


def test_verdict_count():
    assert len(Verdict) == 5


def test_verdict_unique_values():
    values = [
        verdict.value
        for verdict in Verdict
    ]

    assert len(values) == len(set(values))


def create_result(verdict=Verdict.PASS):
    return CheckResult(
        module="authentication",
        name="Login check",
        verdict=verdict,
        expected="HTTP 200",
        actual="HTTP 200",
        duration_ms=15.5,
        recommendation=""
    )


def test_check_result_creation():
    result = create_result()

    assert result.module == "authentication"
    assert result.name == "Login check"
    assert result.verdict == Verdict.PASS
    assert result.expected == "HTTP 200"
    assert result.actual == "HTTP 200"
    assert result.duration_ms == 15.5
    assert result.recommendation == ""


@pytest.mark.parametrize("verdict", list(Verdict))
def test_check_result_all_verdicts(verdict):
    result = create_result(verdict)

    assert result.verdict == verdict


def test_failed_check():
    result = CheckResult(
        module="authorization",
        name="Foreign task access",
        verdict=Verdict.FAIL,
        expected="HTTP 403",
        actual="HTTP 200",
        duration_ms=12.3,
        recommendation="Review access control"
    )

    assert result.verdict == Verdict.FAIL
    assert result.expected != result.actual
    assert result.recommendation == "Review access control"


def test_error_check():
    result = CheckResult(
        module="availability",
        name="Service health",
        verdict=Verdict.ERROR,
        expected="HTTP 200",
        actual="Connection timeout",
        duration_ms=5000,
        recommendation="Check service availability"
    )

    assert result.verdict == Verdict.ERROR
    assert result.duration_ms == 5000


def test_skipped_check():
    result = CheckResult(
        module="concurrency",
        name="Concurrency checks",
        verdict=Verdict.SKIP,
        expected="Disposable database confirmed",
        actual="Confirmation missing",
        duration_ms=0,
        recommendation="Use --confirm-disposable-db"
    )

    assert result.verdict == Verdict.SKIP
    assert result.duration_ms == 0


def test_policy_failure():
    result = CheckResult(
        module="access_policy",
        name="Old JWT after deactivation",
        verdict=Verdict.POLICY_FAIL,
        expected="HTTP 401 or 403",
        actual="HTTP 200",
        duration_ms=10,
        recommendation="Implement token revocation"
    )

    assert result.verdict == Verdict.POLICY_FAIL
    assert result.verdict != Verdict.FAIL


def test_result_as_dictionary():
    result = create_result()
    data = asdict(result)

    assert data["module"] == "authentication"
    assert data["name"] == "Login check"
    assert data["verdict"] == Verdict.PASS
    assert data["duration_ms"] == 15.5


def test_result_replace_module():
    original = create_result()

    updated = replace(
        original,
        module="authorization"
    )

    assert updated.module == "authorization"
    assert original.module == "authentication"
    assert updated.verdict == original.verdict


def test_result_replace_verdict():
    original = create_result()

    updated = replace(
        original,
        verdict=Verdict.FAIL,
        actual="HTTP 500"
    )

    assert updated.verdict == Verdict.FAIL
    assert updated.actual == "HTTP 500"
    assert original.verdict == Verdict.PASS


def test_equal_results():
    first = create_result()
    second = create_result()

    assert first == second


def test_different_results():
    first = create_result(Verdict.PASS)
    second = create_result(Verdict.FAIL)

    assert first != second