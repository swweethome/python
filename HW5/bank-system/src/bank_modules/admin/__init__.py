from datetime import datetime, timezone
from uuid import uuid4

from core.module import BankModule, ModuleContext
from core.protocols import Repository, AuthAPI


class AdminService:
    def __init__(self, ctx):
        self.ctx = ctx

    @property
    def repository(self):
        return self.ctx.registry.get(Repository)

    def require_admin(self):
        auth = self.ctx.registry.get(AuthAPI)
        user = auth.current_user()

        if user["role"] != "admin":
            raise PermissionError(
                "Команда доступна только администратору"
            )

        return user

    def users(self):
        self.require_admin()

        return [
            {
                key: value
                for key, value in user.items()
                if key not in (
                    "password",
                    "password_hash",
                    "salt"
                )
            }
            for user in self.repository.list("users")
        ]

    def set_blocked(self, user_id, blocked):
        admin = self.require_admin()

        if admin["user_id"] == user_id:
            raise ValueError(
                "Нельзя заблокировать собственную учётную запись"
            )

        user = self.repository.get("users", user_id)

        if user is None:
            raise ValueError("Пользователь не найден")

        user["blocked"] = blocked

        self.repository.save("users", user_id, user)

        event = "user.blocked" if blocked else "user.unblocked"

        self.ctx.events.publish(
            event,
            {
                "user_id": user_id,
                "admin_id": admin["user_id"],
                "ts": datetime.now(timezone.utc).isoformat()
            }
        )

        return (
            "Пользователь заблокирован"
            if blocked
            else "Пользователь разблокирован"
        )

    def block(self, user_id):
        return self.set_blocked(user_id, True)

    def unblock(self, user_id):
        return self.set_blocked(user_id, False)

    def on_fraud(self, payload):
        self.repository.save(
            "fraud_alerts",
            uuid4().hex,
            dict(payload)
        )

    def fraud_alerts(self):
        self.require_admin()

        return self.repository.list("fraud_alerts")

    def report(self):
        self.require_admin()

        users = self.repository.list("users")
        accounts = self.repository.list("accounts")
        operations = self.repository.list("report_operations")

        return {
            "users": len(users),
            "blocked_users": sum(
                bool(user.get("blocked"))
                for user in users
            ),
            "accounts": len(accounts),
            "active_accounts": sum(
                not account.get("closed", False)
                for account in accounts
            ),
            "operations": len(operations),
            "reversed_operations": sum(
                bool(record.get("reversed"))
                for record in operations
            ),
            "fraud_alerts": len(
                self.repository.list("fraud_alerts")
            )
        }


class AdminModule(BankModule):
    name = "admin"

    def initialize(self, ctx: ModuleContext):
        service = AdminService(ctx)

        ctx.events.subscribe(
            "fraud.detected",
            service.on_fraud
        )

        ctx.commands.register(
            "admin_users",
            service.users,
            "admin_users — список клиентов"
        )

        ctx.commands.register(
            "admin_block",
            service.block,
            "admin_block <user_id>"
        )

        ctx.commands.register(
            "admin_unblock",
            service.unblock,
            "admin_unblock <user_id>"
        )

        ctx.commands.register(
            "admin_report",
            service.report,
            "admin_report — статистика банка"
        )

        ctx.commands.register(
            "admin_fraud",
            service.fraud_alerts,
            "admin_fraud — подозрительные операции"
        )