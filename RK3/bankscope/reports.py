import json
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
from enum import Enum
from html import escape
from pathlib import Path
import re

STATUSES = (
    "PASS",
    "FAIL",
    "ERROR",
    "SKIP",
    "POLICY_FAIL"
)

SENSITIVE_KEYS = {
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
}


def mask_secrets(value):
    if isinstance(value, dict):
        return {
            key: (
                "***"
                if str(key).lower() in SENSITIVE_KEYS
                else mask_secrets(item)
            )
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [mask_secrets(item) for item in value]

    if isinstance(value, tuple):
        return tuple(mask_secrets(item) for item in value)

    if isinstance(value, str):
        value = re.sub(
            r"(?i)\bBearer\s+[^\s,;\"']+",
            "Bearer ***",
            value
        )

        value = re.sub(
            r"\beyJ[A-Za-z0-9_-]*\."
            r"[A-Za-z0-9_-]+\."
            r"[A-Za-z0-9_-]*",
            "***",
            value
        )

        value = re.sub(
            r"""(?i)(["']?(?:password|passwd|access_token|"""
            r"""refresh_token|token|secret|api_key|"""
            r"""client_secret|x-service-token)["']?\s*[:=]\s*)"""
            r"""(?:"[^"]*"|'[^']*'|[^\s,;}]+)""",
            r"\1***",
            value
        )

    return value

def normalize_result(result):
    data = asdict(result)
    data["verdict"] = result.verdict.value
    return mask_secrets(data)


def build_report(results):
    checks = [
        normalize_result(result)
        for result in results
    ]

    counts = Counter(
        check["verdict"]
        for check in checks
    )

    return {
        "project": "BankScope",
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "total": len(checks),
        "summary": {
            status: counts.get(status, 0)
            for status in STATUSES
        },
        "checks": checks
    }


def save_json(report, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    path.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=4
        ),
        encoding="utf-8"
    )

    return path


def save_html(report, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    cards = ""

    for status, count in report["summary"].items():
        cards += f"""
        <div class="card {status}">
            <h3>{status}</h3>
            <strong>{count}</strong>
        </div>
        """

    rows = ""

    for check in report["checks"]:
        status = escape(str(check["verdict"]))

        rows += f"""
        <tr>
            <td>{escape(str(check["module"]))}</td>
            <td>{escape(str(check["name"]))}</td>
            <td class="{status}">{status}</td>
            <td>{escape(str(check["expected"]))}</td>
            <td>{escape(str(check["actual"]))}</td>
            <td>{escape(str(check["duration_ms"]))}</td>
            <td>{escape(str(check["recommendation"]))}</td>
        </tr>
        """

    html = f"""
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <title>BankScope — отчет аудита</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            background: #fff1f5;
            color: #333333;
            margin: 30px;
        }}

        h1, h2 {{
            color: #9d174d;
        }}

        .header {{
            background: #9d174d;
            color: white;
            padding: 25px;
            border-radius: 12px;
        }}

        .header h1 {{
            color: white;
            margin-top: 0;
        }}

        .summary {{
            display: flex;
            flex-wrap: wrap;
            gap: 15px;
            margin: 25px 0;
        }}

        .card {{
            flex: 1;
            min-width: 120px;
            background: white;
            padding: 20px;
            text-align: center;
            border-radius: 12px;
            box-shadow: 0 2px 8px #fbcfe8;
        }}

        .card strong {{
            font-size: 32px;
        }}

        .PASS {{
            color: #15803d;
            font-weight: bold;
        }}

        .FAIL {{
            color: #dc2626;
            font-weight: bold;
        }}

        .ERROR {{
            color: #ea580c;
            font-weight: bold;
        }}

        .SKIP {{
            color: #64748b;
            font-weight: bold;
        }}

        .POLICY_FAIL {{
            color: #9333ea;
            font-weight: bold;
        }}

        table {{
            width: 100%;
            border-collapse: collapse;
            background: white;
            font-size: 14px;
        }}

        th {{
            background: #be185d;
            color: white;
            padding: 12px;
            text-align: left;
        }}

        td {{
            padding: 10px;
            border-bottom: 1px solid #fbcfe8;
            overflow-wrap: anywhere;
        }}

        tr:nth-child(even) {{
            background: #fdf2f8;
        }}

        tr:hover {{
            background: #fce7f3;
        }}

        .table-container {{
            overflow-x: auto;
        }}

        footer {{
            margin-top: 30px;
            color: #9d174d;
            text-align: center;
        }}
    </style>
</head>
<body>

    <div class="header">
        <h1>BankScope</h1>
        <p>Внешний аудит банковских микросервисов</p>
        <p>Дата: {escape(report["generated_at"])}</p>
        <p>Всего проверок: {report["total"]}</p>
    </div>

    <h2>Сводка результатов</h2>

    <div class="summary">
        {cards}
    </div>

    <h2>Детальные результаты аудита</h2>

    <div class="table-container">
        <table>
            <thead>
                <tr>
                    <th>Модуль</th>
                    <th>Проверка</th>
                    <th>Результат</th>
                    <th>Ожидалось</th>
                    <th>Получено</th>
                    <th>Время, мс</th>
                    <th>Рекомендации</th>
                </tr>
            </thead>
            <tbody>
                {rows}
            </tbody>
        </table>
    </div>

    <footer>
        BankScope | РК-3 | Black Box Security Audit
    </footer>

</body>
</html>
"""

    path.write_text(html, encoding="utf-8")

    return path


def generate_reports(results, output_dir="reports"):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    report = build_report(results)

    json_path = save_json(
        report,
        output_dir / "audit_report.json"
    )

    html_path = save_html(
        report,
        output_dir / "audit_report.html"
    )

    return json_path, html_path