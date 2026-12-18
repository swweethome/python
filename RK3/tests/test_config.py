from urllib.parse import urlparse

import pytest

from bankscope.config import Config


def test_default_config():
    config = Config()

    assert config is not None


def test_required_services():
    config = Config()

    assert set(config.services) == {
        "task",
        "notification",
        "audit"
    }


@pytest.mark.parametrize(
    "service",
    ["task", "notification", "audit"]
)
def test_service_url(service):
    config = Config()

    url = urlparse(config.services[service])

    assert url.scheme in ("http", "https")
    assert url.hostname is not None
    assert url.port is not None


@pytest.mark.parametrize(
    "service",
    ["task", "notification", "audit"]
)
def test_default_services_are_local(service):
    config = Config()

    url = urlparse(config.services[service])

    assert url.hostname in (
        "localhost",
        "127.0.0.1",
        "::1"
    )


@pytest.mark.parametrize(
    "service, expected_port",
    [
        ("task", 8101),
        ("notification", 8102),
        ("audit", 8103)
    ]
)
def test_service_ports(service, expected_port):
    config = Config()

    url = urlparse(config.services[service])

    assert url.port == expected_port


def test_service_urls_are_unique():
    config = Config()

    urls = list(config.services.values())

    assert len(urls) == len(set(urls))


def test_mutations_disabled_by_default():
    config = Config()

    assert config.mutations_allowed is False


def test_default_timeout():
    config = Config()

    assert config.timeout == 5


def test_default_parallelism():
    config = Config()

    assert config.parallelism == 5


def test_timeout_is_positive():
    config = Config()

    assert config.timeout > 0


def test_parallelism_is_positive():
    config = Config()

    assert config.parallelism > 0