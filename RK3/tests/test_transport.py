import httpx
import pytest

from bankscope.config import Config
from bankscope.transport import HttpTransport


@pytest.fixture
def mock_client(monkeypatch):
    original_client = httpx.Client

    requests = []

    state = {
        "status_code": 200,
        "json": {"status": "ok"},
        "error": None
    }

    def handler(request):
        requests.append(request)

        if state["error"] is not None:
            raise state["error"]

        return httpx.Response(
            state["status_code"],
            json=state["json"]
        )

    def client_factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)

        return original_client(*args, **kwargs)

    monkeypatch.setattr(
        httpx,
        "Client",
        client_factory
    )

    config = Config(
        profile="full",
        confirm_disposable_db=True
    )

    transport = HttpTransport(config)

    yield transport, requests, state

    transport.close()


def test_health_request(mock_client):
    transport, requests, state = mock_client

    response = transport.request(
        "task",
        "GET",
        "/health"
    )

    assert response.status_code == 200
    assert response.data == {"status": "ok"}
    assert requests[0].method == "GET"
    assert requests[0].url.path == "/health"


@pytest.mark.parametrize(
    "service, port",
    [
        ("task", 8101),
        ("notification", 8102),
        ("audit", 8103)
    ]
)
def test_service_address(mock_client, service, port):
    transport, requests, state = mock_client

    transport.request(
        service,
        "GET",
        "/health"
    )

    assert requests[0].url.port == port


def test_request_without_token(mock_client):
    transport, requests, state = mock_client

    transport.request(
        "task",
        "GET",
        "/health"
    )

    assert "Authorization" not in requests[0].headers


def test_bearer_token(mock_client):
    transport, requests, state = mock_client

    transport.request(
        "task",
        "GET",
        "/tasks",
        token="synthetic-test-token"
    )

    assert requests[0].headers["Authorization"] == (
        "Bearer synthetic-test-token"
    )


def test_post_json(mock_client):
    transport, requests, state = mock_client

    state["status_code"] = 201
    state["json"] = {"id": 1}

    response = transport.request(
        "task",
        "POST",
        "/tasks",
        token="synthetic-test-token",
        json={"title": "Test task"}
    )

    assert response.status_code == 201
    assert response.data["id"] == 1
    assert requests[0].method == "POST"
    assert b"Test task" in requests[0].content


def test_query_parameters(mock_client):
    transport, requests, state = mock_client

    transport.request(
        "audit",
        "GET",
        "/audit",
        params={"task_id": 15}
    )

    assert requests[0].url.params["task_id"] == "15"


def test_custom_headers(mock_client):
    transport, requests, state = mock_client

    transport.request(
        "task",
        "GET",
        "/health",
        headers={"X-Test": "BankScope"}
    )

    assert requests[0].headers["X-Test"] == "BankScope"


def test_raw_content(mock_client):
    transport, requests, state = mock_client

    state["status_code"] = 422

    response = transport.request(
        "task",
        "POST",
        "/tasks",
        content='{"title":',
        headers={
            "Content-Type": "application/json"
        }
    )

    assert response.status_code == 422
    assert requests[0].content == b'{"title":'


@pytest.mark.parametrize(
    "status_code",
    [400, 401, 403, 404, 409, 422, 500, 503]
)
def test_http_error_responses(mock_client, status_code):
    transport, requests, state = mock_client

    state["status_code"] = status_code

    response = transport.request(
        "task",
        "GET",
        "/tasks"
    )

    assert response.status_code == status_code


def test_connection_error(mock_client):
    transport, requests, state = mock_client

    state["error"] = httpx.ConnectError(
        "Connection refused"
    )

    response = transport.request(
        "task",
        "GET",
        "/health"
    )

    assert response.status_code is None
    assert response.data is None
    assert response.error


def test_timeout_error(mock_client):
    transport, requests, state = mock_client

    state["error"] = httpx.ReadTimeout(
        "Request timeout"
    )

    response = transport.request(
        "task",
        "GET",
        "/health"
    )

    assert response.status_code is None
    assert response.data is None
    assert response.error


def test_multiple_requests(mock_client):
    transport, requests, state = mock_client

    for _ in range(5):
        transport.request(
            "task",
            "GET",
            "/health"
        )

    assert len(requests) == 5