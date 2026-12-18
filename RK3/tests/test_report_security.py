import pytest

from bankscope.reports import mask_secrets


@pytest.mark.parametrize(
    "key",
    [
        "password",
        "passwd",
        "access_token",
        "refresh_token",
        "token",
        "authorization",
        "x-service-token",
        "secret",
        "api_key",
        "client_secret"
    ]
)
def test_sensitive_keys(key):
    result = mask_secrets({key: "synthetic-secret"})

    assert result[key] == "***"


def test_case_insensitive_keys():
    result = mask_secrets({
        "PASSWORD": "test-password",
        "Authorization": "test-token"
    })

    assert result["PASSWORD"] == "***"
    assert result["Authorization"] == "***"


def test_nested_dictionary():
    result = mask_secrets({
        "response": {
            "access_token": "test-token",
            "status": 200
        }
    })

    assert result["response"]["access_token"] == "***"
    assert result["response"]["status"] == 200


def test_nested_list():
    result = mask_secrets([
        {"password": "test-password"},
        {"id": 10}
    ])

    assert result == [
        {"password": "***"},
        {"id": 10}
    ]


def test_tuple():
    result = mask_secrets((
        {"token": "test-token"},
        200
    ))

    assert result == (
        {"token": "***"},
        200
    )


def test_bearer_token():
    result = mask_secrets(
        "Authorization: Bearer synthetic-token"
    )

    assert "synthetic-token" not in result
    assert "***" in result


def test_jwt_token():
    token = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.signature"

    result = mask_secrets(f"Received JWT: {token}")

    assert token not in result
    assert "***" in result


def test_password_in_string():
    result = mask_secrets(
        "password=synthetic-password"
    )

    assert result == "password=***"


def test_password_in_json_string():
    result = mask_secrets(
        '{"password": "synthetic-password"}'
    )

    assert "synthetic-password" not in result
    assert "***" in result


def test_safe_fields_unchanged():
    data = {
        "id": 1,
        "status": "in_progress",
        "duration_ms": 12.5,
        "success": True,
        "error": None
    }

    assert mask_secrets(data) == data


def test_original_data_not_modified():
    original = {
        "password": "test-password",
        "id": 1
    }

    result = mask_secrets(original)

    assert original["password"] == "test-password"
    assert result["password"] == "***"


def test_empty_values():
    assert mask_secrets({}) == {}
    assert mask_secrets([]) == []
    assert mask_secrets("") == ""
    assert mask_secrets(None) is None