from fastapi import HTTPException

from app.config import ADMIN_LOGIN, ADMIN_PASSWORD
from app.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token
)


class AuthService:
    def __init__(self, repository):
        self.repository = repository

    def bootstrap(self):
        departments = [
            ("Кредитный отдел", "CREDIT"),
            ("Комплаенс", "COMPLIANCE"),
            ("Операционный отдел", "OPERATIONS"),
            ("ИТ-отдел", "IT")
        ]

        for name, code in departments:
            if not self.repository.get_department_by_code(code):
                self.repository.add_department(name, code)

        if not self.repository.get_employee_by_login(ADMIN_LOGIN):
            department = self.repository.get_department_by_code("IT")

            self.repository.add_employee(
                login=ADMIN_LOGIN,
                full_name="Администратор системы",
                password_hash=hash_password(ADMIN_PASSWORD),
                department_id=department["id"],
                role="admin"
            )

    def login(self, login, password):
        employee = self.repository.get_employee_by_login(login)

        if not employee or not verify_password(
            password, employee["password_hash"]
        ):
            raise HTTPException(
                status_code=401,
                detail="Неверный логин или пароль"
            )

        if not employee["is_active"]:
            raise HTTPException(
                status_code=403,
                detail="Учётная запись деактивирована"
            )

        token = create_access_token(employee["id"])

        return {
            "access_token": token,
            "token_type": "bearer"
        }

    def get_current_user(self, token):
        employee_id = decode_access_token(token)

        employee = self.repository.get_employee(employee_id)

        if not employee:
            raise HTTPException(
                status_code=401,
                detail="Пользователь не найден"
            )

        if not employee["is_active"]:
            raise HTTPException(
                status_code=403,
                detail="Учётная запись деактивирована"
            )

        return employee

    @staticmethod
    def require_role(user, *roles):
        if user["role"] not in roles:
            raise HTTPException(
                status_code=403,
                detail="Недостаточно прав доступа"
            )