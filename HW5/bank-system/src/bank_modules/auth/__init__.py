import hashlib
import hmac
import secrets

from uuid import uuid4
from datetime import datetime, timezone

from core.module import BankModule, ModuleContext
from core.protocols import Repository, AuthAPI


class AuthService:
    def __init__(self, ctx):
        self.ctx = ctx
        self.user = None

    @property
    def repository(self):
        return self.ctx.registry.get(Repository)

    def hash_password(self, password, salt):
        return hashlib.pbkdf2_hmac(
            "sha256",
            password.encode(),
            bytes.fromhex(salt),
            600000
        ).hex()

    def register(self, login, password):
        login = login.strip()

        if len(login) < 3:
            raise ValueError("Логин слишком короткий")

        if len(password) < 8:
            raise ValueError("Пароль должен содержать минимум 8 символов")

        if any(
            user["login"] == login
            for user in self.repository.list("users")
        ):
            raise ValueError("Пользователь уже существует")

        salt = secrets.token_hex(16)

        user = {
            "user_id": uuid4().hex,
            "login": login,
            "password_hash": self.hash_password(password, salt),
            "salt": salt,
            "role": "client",
            "blocked": False
        }

        self.repository.save(
            "users", user["user_id"], user
        )

        public_user = {
            "user_id": user["user_id"],
            "login": login,
            "role": user["role"]
        }

        self.ctx.events.publish(
            "user.registered", public_user
        )

        return public_user

    def login(self, login, password):
        for user in self.repository.list("users"):
            if user["login"] != login:
                continue

            password_hash = self.hash_password(
                password, user["salt"]
            )

            if not hmac.compare_digest(
                password_hash, user["password_hash"]
            ):
                break

            if user["blocked"]:
                raise ValueError("Пользователь заблокирован")

            self.ctx.events.publish(
                "user.logged_in",
                {
                    "user_id": user["user_id"],
                    "ts": datetime.now(timezone.utc).isoformat()
                }
            )

            self.user = {
                "user_id": user["user_id"],
                "login": user["login"],
                "role": user["role"]
            }

            return self.user.copy()

        raise ValueError("Неверный логин или пароль")

    def logout(self):
        self.user = None
        return "Вы вышли из системы"

    def current_user(self):
        if self.user is None:
            raise PermissionError("Необходимо войти в систему")

        user = self.repository.get(
            "users", self.user["user_id"]
        )

        if user is None or user["blocked"]:
            self.user = None
            raise PermissionError("Доступ запрещён")

        self.user["role"] = user["role"]

        return self.user.copy()


class AuthModule(BankModule):
    name = "auth"

    def initialize(self, ctx: ModuleContext):
        service = AuthService(ctx)

        ctx.registry.register(AuthAPI, service)

        ctx.commands.register(
            "register",
            service.register,
            "register <login> <password>"
        )

        ctx.commands.register(
            "login",
            service.login,
            "login <login> <password>"
        )

        ctx.commands.register(
            "logout",
            service.logout,
            "Выход из системы"
        )

        ctx.commands.register(
            "whoami",
            service.current_user,
            "Текущий пользователь"
        )