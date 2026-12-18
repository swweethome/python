from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from bankscope.analysis import Verdict
from bankscope.scenarios.performance import (
    percentile95,
    calculate_statistics,
    run
)


def test_percentile95_fifty_values():
    values = list(range(1, 51))

    assert percentile95(values) == 48


def test_percentile95_hundred_values():
    values = list(range(1, 101))

    assert percentile95(values) == 95


def test_percentile95_unsorted():
    values = list(range(50, 0, -1))

    assert percentile95(values) == 48


def test_percentile95_single_value():
    assert percentile95([15]) == 15


def test_percentile95_two_values():
    assert percentile95([10, 20]) == 20


def test_percentile95_equal_values():
    assert percentile95([10] * 50) == 10


def test_percentile95_zero_values():
    assert percentile95([0, 0, 0]) == 0


def test_percentile95_decimal_values():
    assert percentile95([1.5, 2.5, 3.5]) == 3.5


def test_percentile95_empty():
    with pytest.raises(ValueError):
        percentile95([])


def test_percentile95_preserves_input():
    values = [30, 10, 20]

    percentile95(values)

    assert values == [30, 10, 20]


def test_statistics():
    stats = calculate_statistics(
        [10, 20, 30, 40, 50]
    )

    assert stats == {
        "count": 5,
        "min": 10,
        "max": 50,
        "mean": 30,
        "median": 30,
        "p95": 50
    }


def test_statistics_even_count():
    stats = calculate_statistics(
        [10, 20, 30, 40]
    )

    assert stats["median"] == 25
    assert stats["mean"] == 25


def test_statistics_single_value():
    stats = calculate_statistics([15])

    assert stats["count"] == 1
    assert stats["min"] == 15
    assert stats["max"] == 15
    assert stats["mean"] == 15
    assert stats["median"] == 15
    assert stats["p95"] == 15


def test_statistics_empty():
    with pytest.raises(ValueError):
        calculate_statistics([])


def test_statistics_rounding():
    stats = calculate_statistics(
        [1.1234, 2.5678]
    )

    assert stats["min"] == 1.12
    assert stats["max"] == 2.57
    assert stats["p95"] == 2.57


def test_statistics_unsorted():
    stats = calculate_statistics(
        [50, 10, 30, 20, 40]
    )

    assert stats["min"] == 10
    assert stats["max"] == 50
    assert stats["median"] == 30


def test_statistics_equal_values():
    stats = calculate_statistics([5] * 50)

    assert stats["count"] == 50
    assert stats["min"] == 5
    assert stats["max"] == 5
    assert stats["mean"] == 5
    assert stats["median"] == 5
    assert stats["p95"] == 5


def test_statistics_outlier():
    values = [10] * 49 + [1000]

    stats = calculate_statistics(values)

    assert stats["max"] == 1000
    assert stats["median"] == 10
    assert stats["p95"] == 10
    assert stats["mean"] == 29.8


def test_performance_login_failure():
    transport = Mock()

    transport.request.return_value = SimpleNamespace(
        status_code=401,
        data=None,
        error=None
    )

    results = run(
        transport,
        login="test_user",
        password="synthetic_password"
    )

    assert len(results) == 1
    assert results[0].verdict == Verdict.ERROR
    assert results[0].module == "performance"


def test_performance_network_exception():
    transport = Mock()

    transport.request.side_effect = RuntimeError(
        "Synthetic network error"
    )

    results = run(
        transport,
        login="test_user",
        password="synthetic_password"
    )

    assert len(results) == 1
    assert results[0].verdict == Verdict.ERROR