from unittest.mock import Mock

import pytest

from bankscope.analysis import Verdict
from bankscope.config import Config
from bankscope.scenarios import (
    availability,
    authentication,
    authorization,
    validation,
    business_logic,
    access_policy
)


MUTATION_MODULES = [
    authorization,
    validation,
    business_logic,
    access_policy
]


ALL_MODULES = [
    availability,
    authentication,
    authorization,
    validation,
    business_logic,
    access_policy
]


@pytest.mark.parametrize("module", ALL_MODULES)
def test_module_has_run(module):
    assert hasattr(module, "run")
    assert callable(module.run)


@pytest.mark.parametrize("module", MUTATION_MODULES)
def test_safe_profile(module):
    transport = Mock()

    config = Config(
        profile="safe",
        confirm_disposable_db=False
    )

    results = module.run(
        transport,
        config=config
    )

    assert len(results) == 1
    assert results[0].verdict == Verdict.SKIP

    transport.request.assert_not_called()


@pytest.mark.parametrize("module", MUTATION_MODULES)
def test_full_without_confirmation(module):
    transport = Mock()

    config = Config(
        profile="full",
        confirm_disposable_db=False
    )

    results = module.run(
        transport,
        config=config
    )

    assert len(results) == 1
    assert results[0].verdict == Verdict.SKIP

    transport.request.assert_not_called()


@pytest.mark.parametrize("module", MUTATION_MODULES)
def test_safe_with_confirmation(module):
    transport = Mock()

    config = Config(
        profile="safe",
        confirm_disposable_db=True
    )

    results = module.run(
        transport,
        config=config
    )

    assert len(results) == 1
    assert results[0].verdict == Verdict.SKIP

    transport.request.assert_not_called()


@pytest.mark.parametrize("module", MUTATION_MODULES)
def test_missing_config(module):
    transport = Mock()

    results = module.run(transport)

    assert len(results) == 1
    assert results[0].verdict == Verdict.SKIP

    transport.request.assert_not_called()


@pytest.mark.parametrize("module", MUTATION_MODULES)
def test_network_exception(module):
    transport = Mock()

    transport.request.side_effect = RuntimeError(
        "Synthetic network error"
    )

    config = Config(
        profile="full",
        confirm_disposable_db=True
    )

    results = module.run(
        transport,
        login="test_user",
        password="synthetic_password",
        config=config
    )

    assert len(results) == 1
    assert results[0].verdict == Verdict.ERROR


@pytest.mark.parametrize("module", MUTATION_MODULES)
def test_skip_module_name(module):
    transport = Mock()

    config = Config()

    results = module.run(
        transport,
        config=config
    )

    expected_name = module.__name__.split(".")[-1]

    assert results[0].module == expected_name
    assert results[0].verdict == Verdict.SKIP