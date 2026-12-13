from uuid import uuid4
from datetime import datetime, timezone

from core.module import BankModule, ModuleContext
from core.protocols import Repository, AuthAPI


class AuditService:
    def __init__(self, ctx):
        self.ctx = ctx

    @property
    def repository(self):
        return self.ctx.registry.get(Repository)

    def record(self, event, payload):
        audit_id = uuid4().hex

        safe_payload = {
            key: value
            for key, value in payload.items()
            if key not in (
                "password",
                "password_hash",
                "salt"
            )
        }

        record = {
            "audit_id": audit_id,
            "event": event,
            "payload": safe_payload,
            "ts": datetime.now(timezone.utc).isoformat()
        }

        self.repository.save(
            "audit_log",
            audit_id,
            record
        )

    def show(self, event_type=None):
        auth = self.ctx.registry.get(AuthAPI)
        user = auth.current_user()

        if user["role"] != "admin":
            raise PermissionError(
                "Журнал аудита доступен только администратору"
            )

        records = self.repository.list("audit_log")

        if event_type:
            records = [
                record
                for record in records
                if record["event"] == event_type
            ]

        return records


class AuditLogModule(BankModule):
    name = "audit_log"

    def initialize(self, ctx: ModuleContext):
        service = AuditService(ctx)

        events = (
            "user.registered",
            "user.logged_in",
            "account.opened",
            "account.closed",
            "deposit.requested",
            "money.deposited",
            "withdrawal.requested",
            "money.withdrawn",
            "transfer.requested",
            "transfer.completed",
            "transfer.rejected",
            "fee.charged",
            "fraud.detected",
            "operation.reversed",
            "user.blocked",
            "user.unblocked"
        )

        for event in events:
            ctx.events.subscribe(
                event,
                lambda payload, event=event:
                service.record(event, payload)
            )

        ctx.commands.register(
            "audit",
            service.show,
            "audit [event_type]"
        )