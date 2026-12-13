import csv
import json

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from core.module import BankModule, ModuleContext
from core.protocols import Repository, AuthAPI, AccountsAPI
from core.events import OperationRejected


class ReportService:
    def __init__(self, ctx):
        self.ctx = ctx

    @property
    def repository(self):
        return self.ctx.registry.get(Repository)

    def record(self, event, payload):
        record = dict(payload)
        record["event"] = event
        record["reversed"] = False

        record.setdefault(
            "ts",
            datetime.now(timezone.utc).isoformat()
        )

        self.repository.save(
            "report_operations",
            record["operation_id"],
            record
        )

    def account_event(self, event, payload):
        self.repository.save(
            "account_history",
            f"{payload['account_id']}:{event}",
            {**payload, "event": event}
        )

    def record_fee(self, payload):
        self.repository.save(
            "report_fees",
            payload["operation_id"],
            dict(payload)
        )

    def statement(
        self,
        account_id,
        date_from="",
        date_to="",
        operation_type=""
    ):
        auth = self.ctx.registry.get(AuthAPI)
        accounts = self.ctx.registry.get(AccountsAPI)

        user = auth.current_user()
        account = accounts.get_account(account_id)

        if (
            account["owner_id"] != user["user_id"]
            and user["role"] != "admin"
        ):
            raise PermissionError("Нет доступа к счёту")

        result = []

        for record in self.repository.list("report_operations"):
            related = (
                record.get("account_id") == account_id
                or record.get("from") == account_id
                or record.get("to") == account_id
            )

            if not related:
                continue

            date = record["ts"][:10]

            if date_from and date < date_from:
                continue

            if date_to and date > date_to:
                continue

            if operation_type and record["event"] != operation_type:
                continue

            result.append(record)

        return sorted(result, key=lambda item: item["ts"])

    def export(
        self,
        account_id,
        file_format="csv",
        date_from="",
        date_to="",
        operation_type=""
    ):
        records = self.statement(
            account_id,
            date_from,
            date_to,
            operation_type
        )

        if file_format not in ("csv", "json"):
            raise ValueError("Допустимые форматы: csv, json")

        directory = Path("exports")
        directory.mkdir(exist_ok=True)

        path = directory / f"statement_{account_id}.{file_format}"

        if file_format == "json":
            with path.open("w", encoding="utf-8") as file:
                json.dump(
                    records,
                    file,
                    ensure_ascii=False,
                    indent=4,
                    default=str
                )

        else:
            fields = sorted({
                key
                for record in records
                for key in record
            })

            if not fields:
                fields = ["operation_id", "event", "ts"]

            with path.open(
                "w",
                encoding="utf-8-sig",
                newline=""
            ) as file:
                writer = csv.DictWriter(file, fieldnames=fields)
                writer.writeheader()
                writer.writerows(records)

        return f"Выписка сохранена: {path}"

    def reverse(self, operation_id, reason="Отмена операции"):
        auth = self.ctx.registry.get(AuthAPI)
        user = auth.current_user()

        if user["role"] != "admin":
            raise PermissionError("Откат доступен только администратору")

        record = self.repository.get(
            "report_operations",
            operation_id
        )

        if record is None:
            raise ValueError("Операция не найдена")

        if record["reversed"]:
            raise OperationRejected("Операция уже отменена")

        self.ctx.events.publish(
            "operation.reversal_requested",
            {
                "operation_id": operation_id,
                "reason": reason,
                "operation": record
            }
        )

        record["reversed"] = True
        record["reversal_reason"] = reason
        record["reversal_ts"] = datetime.now(
            timezone.utc
        ).isoformat()

        self.repository.save(
            "report_operations",
            operation_id,
            record
        )

        self.ctx.events.publish(
            "operation.reversed",
            {
                "operation_id": operation_id,
                "reason": reason,
                "operation": record
            }
        )

        return "Операция отменена"


class ReportsModule(BankModule):
    name = "reports"

    def initialize(self, ctx: ModuleContext):
        service = ReportService(ctx)

        for event in (
            "money.deposited",
            "money.withdrawn",
            "transfer.completed"
        ):
            ctx.events.subscribe(
                event,
                lambda payload, event=event:
                service.record(event, payload)
            )

        for event in ("account.opened", "account.closed"):
            ctx.events.subscribe(
                event,
                lambda payload, event=event:
                service.account_event(event, payload)
            )

        ctx.events.subscribe(
            "fee.charged",
            service.record_fee
        )

        ctx.commands.register(
            "statement",
            service.statement,
            "statement <account_id> [date_from] [date_to] [event]"
        )

        ctx.commands.register(
            "export",
            service.export,
            "export <account_id> [csv/json]"
        )

        ctx.commands.register(
            "reverse",
            service.reverse,
            "reverse <operation_id> [reason]"
        )