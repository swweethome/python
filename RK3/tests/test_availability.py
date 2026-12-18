from unittest.mock import Mock

import pytest

from bankscope.analysis import Verdict
from bankscope.scenarios.availability import (
    EXPECTED_ROUTES,
    run
)


def response(status_code, data=None, error=None):
    return Mock(
        status_code=status_code,
        data=data,
        duration_ms=10.0,
        error=error
    )


def make_openapi(service):
    paths = {}

    for path, methods in EXPECTED_ROUTES[service].items():
        paths[path] = {}

        for method in methods:
            paths[path][method.lower()] = {
                "responses": {
                    "200": {
                        "description": "Successful response"
                    }
                }
            }

    return {
        "openapi": "3.1.0",
        "paths": paths
    }


def make_transport(
    health_status=200,
    openapi_status=200,
    invalid_spec=False,
    missing_routes=False
):
    transport = Mock()

    def request(service, method, path, **kwargs):
        if path == "/health":
            return response(
                health_status,
                {"status": "ok"},
                error=(
                    "Connection failed"
                    if health_status is None
                    else None
                )
            )

        if path == "/openapi.json":
            if invalid_spec:
                return response(
                    openapi_status,
                    {"invalid": True}
                )

            if missing_routes:
                return response(
                    openapi_status,
                    {"paths": {}}
                )

            return response(
                openapi_status,
                make_openapi(service),
                error=(
                    "Connection failed"
                    if openapi_status is None
                    else None
                )
            )

        raise AssertionError(
            f"Unexpected request: {method} {path}"
        )

    transport.request.side_effect = request

    return transport


def test_all_services_available():
    results = run(make_transport())

    assert results
    assert all(
        result.verdict == Verdict.PASS
        for result in results
    )


def test_all_services_checked():
    transport = make_transport()

    run(transport)

    calls = [
        call.args
        for call in transport.request.call_args_list
    ]

    for service in EXPECTED_ROUTES:
        assert (service, "GET", "/health") in calls
        assert (service, "GET", "/openapi.json") in calls


@pytest.mark.parametrize("status", [404, 500, 503])
def test_health_failure(status):
    results = run(
        make_transport(health_status=status)
    )

    assert any(
        result.verdict == Verdict.FAIL
        for result in results
    )


def test_health_network_error():
    results = run(
        make_transport(health_status=None)
    )

    assert any(
        result.verdict == Verdict.ERROR
        for result in results
    )


@pytest.mark.parametrize("status", [404, 500, 503])
def test_openapi_failure(status):
    results = run(
        make_transport(openapi_status=status)
    )

    assert any(
        result.verdict == Verdict.FAIL
        for result in results
    )


def test_openapi_network_error():
    results = run(
        make_transport(openapi_status=None)
    )

    assert any(
        result.verdict == Verdict.ERROR
        for result in results
    )


def test_invalid_openapi():
    results = run(
        make_transport(invalid_spec=True)
    )

    assert any(
        result.verdict in (Verdict.FAIL, Verdict.ERROR)
        for result in results
    )


def test_missing_routes():
    results = run(
        make_transport(missing_routes=True)
    )

    assert any(
        result.verdict == Verdict.FAIL
        for result in results
    )


def test_module_name():
    results = run(make_transport())

    assert all(
        result.module == "availability"
        for result in results
    )


def test_results_have_expected_and_actual():
    results = run(make_transport())

    for result in results:
        assert result.expected is not None
        assert result.actual is not None