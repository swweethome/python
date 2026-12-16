import sqlite3

from fastapi import HTTPException

from app.security import hash_password
from app.services.auth_service import AuthService


class DirectoryService:
    def __init__(self, repository):
        self.repository = repository

    def create_department(self, data, user):
        AuthService.require_role(user, "admin")

        code = data.code.upper()

        if self.repository.get_department_by_code(code):
            raise HTTPException(
                status_code=409,
                detail="Отдел с таким кодом уже существует"
            )

        try:
            return self.repository.add_department(
                name=data.name,
                code=code
            )
        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=409,
                detail="Не удалось создать отдел"
            )

    def get_departments(self, user):
        return self.repository.get_departments()

    def create_employee(self, data, user):
        AuthService.require_role(user, "admin")

        department = self.repository.get_department(
            data.department_id
        )

        if not department:
            raise HTTPException(
                status_code=404,
                detail="Отдел не найден"
            )

        if self.repository.get_employee_by_login(data.login):
            raise HTTPException(
                status_code=409,
                detail="Сотрудник с таким логином уже существует"
            )

        try:
            return self.repository.add_employee(
                login=data.login,
                full_name=data.full_name,
                password_hash=hash_password(data.password),
                department_id=data.department_id,
                role=data.role.value
            )
        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=409,
                detail="Не удалось создать сотрудника"
            )

    def get_employees(self, user, department_id=None):
        if user["role"] == "admin":
            return self.repository.get_employees(department_id)

        if (
            department_id is not None
            and department_id != user["department_id"]
        ):
            raise HTTPException(
                status_code=403,
                detail="Нет доступа к сотрудникам другого отдела"
            )

        return self.repository.get_employees(
            user["department_id"]
        )

    def assign_manager(self, department_id, manager_id, user):
        AuthService.require_role(user, "admin")

        department = self.repository.get_department(
            department_id
        )

        if not department:
            raise HTTPException(
                status_code=404,
                detail="Отдел не найден"
            )

        manager = self.repository.get_employee(manager_id)

        if not manager:
            raise HTTPException(
                status_code=404,
                detail="Сотрудник не найден"
            )

        if not manager["is_active"]:
            raise HTTPException(
                status_code=400,
                detail="Сотрудник деактивирован"
            )

        if manager["department_id"] != department_id:
            raise HTTPException(
                status_code=400,
                detail="Сотрудник принадлежит другому отделу"
            )

        if manager["role"] != "manager":
            raise HTTPException(
                status_code=400,
                detail="Сотрудник должен иметь роль manager"
            )

        return self.repository.assign_manager(
            department_id,
            manager_id
        )

    def set_employee_state(self, employee_id, is_active, user):
        AuthService.require_role(user, "admin")

        employee = self.repository.get_employee(employee_id)

        if not employee:
            raise HTTPException(
                status_code=404,
                detail="Сотрудник не найден"
            )

        if employee_id == user["id"] and not is_active:
            raise HTTPException(
                status_code=400,
                detail="Нельзя деактивировать собственную учётную запись"
            )

        return self.repository.set_employee_state(
            employee_id,
            is_active
        )