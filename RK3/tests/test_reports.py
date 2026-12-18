import json

import pytest

from bankscope.analysis import CheckResult, Verdict
from bankscope.reports import (
    normalize_result,
    build_report,
    save_json,
    save_html,
    generate_reports
)


def create_result(verdict=Verdict.PASS, name="Test check"):
    return CheckResult(
        module="authentication",
        name=name,
        verdict=verdict,
        expected="HTTP 200",
        actual="HTTP 200",
        duration_ms=12.5,
        recommendation=""
    )


@pytest.fixture
def sample_results():
    return [
        create_result(Verdict.PASS),
        create_result(Verdict.PASS),
        create_result(Verdict.FAIL),
        create_result(Verdict.ERROR),
        create_result(Verdict.SKIP),
        create_result(Verdict.POLICY_FAIL)
    ]


@pytest.mark.parametrize("verdict", list(Verdict))
def test_normalize_result(verdict):
    result = create_result(verdict)
    data = normalize_result(result)

    assert isinstance(data, dict)
    assert data["verdict"] == verdict.value
    assert data["module"] == "authentication"
    assert data["duration_ms"] == 12.5


def test_report_project_name(sample_results):
    report = build_report(sample_results)

    assert report["project"] == "BankScope"


def test_report_total(sample_results):
    report = build_report(sample_results)

    assert report["total"] == 6


def test_report_summary(sample_results):
    report = build_report(sample_results)

    assert report["summary"] == {
        "PASS": 2,
        "FAIL": 1,
        "ERROR": 1,
        "SKIP": 1,
        "POLICY_FAIL": 1
    }


def test_report_summary_total(sample_results):
    report = build_report(sample_results)

    assert sum(report["summary"].values()) == report["total"]


def test_report_checks(sample_results):
    report = build_report(sample_results)

    assert len(report["checks"]) == 6
    assert report["checks"][0]["verdict"] == "PASS"


def test_report_timestamp(sample_results):
    report = build_report(sample_results)

    assert report["generated_at"]
    assert isinstance(report["generated_at"], str)


def test_empty_report():
    report = build_report([])

    assert report["total"] == 0
    assert report["checks"] == []
    assert all(
        count == 0
        for count in report["summary"].values()
    )


def test_report_missing_verdicts():
    report = build_report([create_result()])

    assert report["summary"]["PASS"] == 1
    assert report["summary"]["FAIL"] == 0
    assert report["summary"]["ERROR"] == 0
    assert report["summary"]["SKIP"] == 0
    assert report["summary"]["POLICY_FAIL"] == 0


def test_save_json(tmp_path, sample_results):
    report = build_report(sample_results)

    path = save_json(
        report,
        tmp_path / "report.json"
    )

    assert path.exists()
    assert path.suffix == ".json"


def test_json_content(tmp_path, sample_results):
    report = build_report(sample_results)

    path = save_json(
        report,
        tmp_path / "report.json"
    )

    loaded = json.loads(
        path.read_text(encoding="utf-8")
    )

    assert loaded == report


def test_json_creates_directory(tmp_path):
    path = save_json(
        build_report([]),
        tmp_path / "nested" / "report.json"
    )

    assert path.exists()
    assert path.parent.exists()


def test_save_html(tmp_path, sample_results):
    path = save_html(
        build_report(sample_results),
        tmp_path / "report.html"
    )

    assert path.exists()
    assert path.suffix == ".html"


def test_html_content(tmp_path, sample_results):
    path = save_html(
        build_report(sample_results),
        tmp_path / "report.html"
    )

    content = path.read_text(encoding="utf-8")

    assert "BankScope" in content
    assert "<table>" in content
    assert "Test check" in content
    assert "authentication" in content
    assert "HTTP 200" in content


@pytest.mark.parametrize("verdict", list(Verdict))
def test_html_verdicts(tmp_path, verdict):
    path = save_html(
        build_report([create_result(verdict)]),
        tmp_path / "report.html"
    )

    content = path.read_text(encoding="utf-8")

    assert f'class="{verdict.value}"' in content


def test_html_escaping(tmp_path):
    result = create_result(
        name="<script>alert(1)</script>"
    )

    path = save_html(
        build_report([result]),
        tmp_path / "report.html"
    )

    content = path.read_text(encoding="utf-8")

    assert "<script>alert(1)</script>" not in content
    assert "&lt;script&gt;" in content


def test_html_creates_directory(tmp_path):
    path = save_html(
        build_report([]),
        tmp_path / "nested" / "report.html"
    )

    assert path.exists()


def test_generate_reports(tmp_path, sample_results):
    json_path, html_path = generate_reports(
        sample_results,
        tmp_path
    )

    assert json_path.exists()
    assert html_path.exists()
    assert json_path.name == "audit_report.json"
    assert html_path.name == "audit_report.html"


def test_generate_empty_reports(tmp_path):
    json_path, html_path = generate_reports(
        [],
        tmp_path
    )

    assert json_path.exists()
    assert html_path.exists()

    data = json.loads(
        json_path.read_text(encoding="utf-8")
    )

    assert data["total"] == 0


def test_unicode_report(tmp_path):
    result = create_result(
        name="Проверка безопасности"
    )

    json_path, html_path = generate_reports(
        [result],
        tmp_path
    )

    assert "Проверка безопасности" in json_path.read_text(
        encoding="utf-8"
    )

    assert "Проверка безопасности" in html_path.read_text(
        encoding="utf-8"
    )