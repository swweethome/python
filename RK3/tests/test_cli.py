import pytest

from bankscope.cli import build_parser
from bankscope.config import Config


@pytest.fixture
def parser():
    return build_parser()


def test_parser_created(parser):
    assert parser is not None


def test_default_task_url(parser):
    args = parser.parse_args([])

    assert args.task_url == Config().task_url


def test_default_notification_url(parser):
    args = parser.parse_args([])

    assert args.notification_url == Config().notification_url


def test_default_audit_url(parser):
    args = parser.parse_args([])

    assert args.audit_url == Config().audit_url


def test_default_timeout(parser):
    args = parser.parse_args([])

    assert args.timeout == 5


def test_default_parallelism(parser):
    args = parser.parse_args([])

    assert args.parallelism == 5


def test_default_profile(parser):
    args = parser.parse_args([])

    assert args.profile == "safe"


def test_default_module(parser):
    args = parser.parse_args([])

    assert args.module == "all"


def test_default_confirmation(parser):
    args = parser.parse_args([])

    assert args.confirm_disposable_db is False


@pytest.mark.parametrize(
    "profile",
    ["safe", "full"]
)
def test_valid_profile(parser, profile):
    args = parser.parse_args([
        "--profile", profile
    ])

    assert args.profile == profile


@pytest.mark.parametrize(
    "module",
    ["all", "availability", "authentication"]
)
def test_valid_module(parser, module):
    args = parser.parse_args([
        "--module", module
    ])

    assert args.module == module


def test_confirmation_flag(parser):
    args = parser.parse_args([
        "--confirm-disposable-db"
    ])

    assert args.confirm_disposable_db is True


def test_custom_timeout(parser):
    args = parser.parse_args([
        "--timeout", "10"
    ])

    assert args.timeout == 10


def test_custom_parallelism(parser):
    args = parser.parse_args([
        "--parallelism", "8"
    ])

    assert args.parallelism == 8


def test_custom_login(parser):
    args = parser.parse_args([
        "--login", "test_admin"
    ])

    assert args.login == "test_admin"


def test_custom_task_url(parser):
    args = parser.parse_args([
        "--task-url", "http://localhost:9101"
    ])

    assert args.task_url == "http://localhost:9101"


def test_custom_notification_url(parser):
    args = parser.parse_args([
        "--notification-url", "http://localhost:9102"
    ])

    assert args.notification_url == "http://localhost:9102"


def test_custom_audit_url(parser):
    args = parser.parse_args([
        "--audit-url", "http://localhost:9103"
    ])

    assert args.audit_url == "http://localhost:9103"


def test_invalid_profile(parser):
    with pytest.raises(SystemExit) as error:
        parser.parse_args([
            "--profile", "unknown"
        ])

    assert error.value.code == 2


def test_invalid_module(parser):
    with pytest.raises(SystemExit) as error:
        parser.parse_args([
            "--module", "unknown"
        ])

    assert error.value.code == 2


def test_invalid_timeout(parser):
    with pytest.raises(SystemExit):
        parser.parse_args([
            "--timeout", "invalid"
        ])


def test_invalid_parallelism(parser):
    with pytest.raises(SystemExit):
        parser.parse_args([
            "--parallelism", "invalid"
        ])


def test_unknown_argument(parser):
    with pytest.raises(SystemExit):
        parser.parse_args([
            "--unknown"
        ])


def test_help(parser, capsys):
    with pytest.raises(SystemExit) as error:
        parser.parse_args(["--help"])

    assert error.value.code == 0

    output = capsys.readouterr().out

    assert "BankScope" in output
    assert "--profile" in output
    assert "--module" in output
    assert "--confirm-disposable-db" in output


def test_full_configuration(parser):
    args = parser.parse_args([
        "--task-url", "http://localhost:8101",
        "--notification-url", "http://localhost:8102",
        "--audit-url", "http://localhost:8103",
        "--timeout", "15",
        "--parallelism", "5",
        "--profile", "full",
        "--confirm-disposable-db",
        "--module", "all",
        "--login", "admin"
    ])

    assert args.task_url == "http://localhost:8101"
    assert args.notification_url == "http://localhost:8102"
    assert args.audit_url == "http://localhost:8103"
    assert args.timeout == 15
    assert args.parallelism == 5
    assert args.profile == "full"
    assert args.confirm_disposable_db is True
    assert args.module == "all"
    assert args.login == "admin"

from unittest.mock import Mock, patch

from bankscope import cli
from bankscope.analysis import CheckResult, Verdict
from bankscope.config import Config

def cli_test_result(verdict=Verdict.PASS):
    return CheckResult(
        module="availability",
        name="Synthetic CLI test",
        verdict=verdict,
        expected="HTTP 200",
        actual="HTTP 200",
        duration_ms=10.0,
        recommendation=""
    )

def test_execute_availability():
    transport = Mock()
    config = Config()
    runner = Mock(return_value=[cli_test_result()])

    with patch.dict(
            cli.MODULES,
            {"availability": runner}
    ):
        results = cli.execute_module(
            "availability",
            transport,
            config
        )

    runner.assert_called_once_with(transport)

    assert len(results) == 1
    assert results[0].verdict == Verdict.PASS

def test_execute_authentication():
    transport = Mock()
    config = Config()
    runner = Mock(return_value=[cli_test_result()])

    with patch.dict(
            cli.MODULES,
            {"authentication": runner}
    ):
        results = cli.execute_module(
            "authentication",
            transport,
            config,
            "admin",
            "synthetic-password"
        )

    assert len(results) == 1
    assert runner.call_count == 1

def test_execute_mutation_module():
    transport = Mock()

    config = Config(
        profile="full",
        confirm_disposable_db=True
    )

    runner = Mock(return_value=[cli_test_result()])

    with patch.dict(
            cli.MODULES,
            {"authorization": runner}
    ):
        results = cli.execute_module(
            "authorization",
            transport,
            config,
            "admin",
            "synthetic-password"
        )

    assert len(results) == 1
    assert runner.call_count == 1

def test_execute_module_exception():
    runner = Mock(
        side_effect=RuntimeError(
            "Synthetic execution error"
        )
    )

    with patch.dict(
            cli.MODULES,
            {"availability": runner}
    ):
        results = cli.execute_module(
            "availability",
            Mock(),
            Config()
        )

    assert len(results) == 1
    assert results[0].verdict == Verdict.ERROR

def test_print_summary(capsys):
    results = [
        cli_test_result(Verdict.PASS),
        cli_test_result(Verdict.FAIL),
        cli_test_result(Verdict.ERROR),
        cli_test_result(Verdict.SKIP),
        cli_test_result(Verdict.POLICY_FAIL)
    ]

    cli.print_summary(results)

    output = capsys.readouterr().out

    for verdict in Verdict:
        assert verdict.value in output

def test_main_availability(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "sys.argv",
        [
            "bankscope",
            "--module", "availability",
            "--output-dir", str(tmp_path)
        ]
    )

    with patch.object(
            cli, "HttpTransport"
    ) as transport_factory, patch.object(
        cli, "execute_module",
        return_value=[cli_test_result()]
    ) as execute, patch.object(
        cli, "getpass"
    ) as password_prompt:
        cli.main()

        execute.assert_called_once()
        password_prompt.assert_not_called()

        transport_factory.return_value.close.assert_called_once()

    assert (tmp_path / "audit_report.json").exists()
    assert (tmp_path / "audit_report.html").exists()

def test_main_authentication(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "sys.argv",
        [
            "bankscope",
            "--module", "authentication",
            "--login", "admin",
            "--output-dir", str(tmp_path)
        ]
    )

    with patch.object(
            cli, "HttpTransport"
    ) as transport_factory, patch.object(
        cli, "execute_module",
        return_value=[cli_test_result()]
    ) as execute, patch.object(
        cli, "getpass",
        return_value="synthetic-password"
    ) as password_prompt:
        cli.main()

        password_prompt.assert_called_once()
        execute.assert_called_once()

        transport_factory.return_value.close.assert_called_once()

    assert (tmp_path / "audit_report.json").exists()
    assert (tmp_path / "audit_report.html").exists()

def test_main_all_modules(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "sys.argv",
        [
            "bankscope",
            "--module", "all",
            "--profile", "full",
            "--confirm-disposable-db",
            "--output-dir", str(tmp_path)
        ]
    )

    with patch.object(
            cli, "HttpTransport"
    ) as transport_factory, patch.object(
        cli, "execute_module",
        return_value=[cli_test_result()]
    ) as execute, patch.object(
        cli, "getpass",
        return_value="synthetic-password"
    ):
        cli.main()

        assert execute.call_count == len(cli.MODULES)

        transport_factory.return_value.close.assert_called_once()

    assert (tmp_path / "audit_report.json").exists()
    assert (tmp_path / "audit_report.html").exists()

def test_main_closes_transport_on_error(
        monkeypatch,
        tmp_path
):
    monkeypatch.setattr(
        "sys.argv",
        [
            "bankscope",
            "--module", "availability",
            "--output-dir", str(tmp_path)
        ]
    )

    with patch.object(
            cli, "HttpTransport"
    ) as transport_factory, patch.object(
        cli, "execute_module",
        side_effect=RuntimeError("Synthetic error")
    ):
        with pytest.raises(RuntimeError):
            cli.main()

        transport_factory.return_value.close.assert_called_once()

@pytest.mark.parametrize(
    "argument, value",
    [
        ("--timeout", "0"),
        ("--timeout", "-1"),
        ("--parallelism", "0"),
        ("--parallelism", "-1")
    ]
)
def test_main_invalid_numeric_values(
        monkeypatch,
        argument,
        value
):
    monkeypatch.setattr(
        "sys.argv",
        ["bankscope", argument, value]
    )

    with pytest.raises(SystemExit):
        cli.main()