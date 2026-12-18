from bankscope.generators import (
    department_payload,
    employee_payload,
    task_payload,
    manager_payload
)


class Fixtures:

    def __init__(self, transport, admin_token, config):
        self.transport = transport
        self.admin_token = admin_token
        self.config = config

        if not config.mutations_allowed:
            raise RuntimeError(
                "Создание тестовых данных не разрешено"
            )

    def request(
        self,
        method,
        path,
        token,
        payload=None,
        expected=200
    ):
        response = self.transport.request(
            "task",
            method,
            path,
            token=token,
            json=payload
        )

        if response.status_code is None:
            raise RuntimeError(
                "Не удалось получить HTTP-ответ"
            )

        if response.status_code != expected:
            raise RuntimeError(
                f"{method} {path}: "
                f"ожидался HTTP {expected}, "
                f"получен HTTP {response.status_code}"
            )

        return response.data

    def create_department(self, prefix="audit"):
        return self.request(
            "POST",
            "/departments",
            self.admin_token,
            payload=department_payload(prefix),
            expected=201
        )

    def create_employee(
        self,
        department_id,
        role="employee"
    ):
        payload = employee_payload(
            department_id,
            role
        )

        employee = self.request(
            "POST",
            "/employees",
            self.admin_token,
            payload=payload,
            expected=201
        )

        login_data = self.request(
            "POST",
            "/auth/login",
            None,
            payload={
                "login": payload["login"],
                "password": payload["password"]
            },
            expected=200
        )

        return {
            **employee,
            "token": login_data["access_token"]
        }

    def assign_manager(
        self,
        department_id,
        manager_id
    ):
        return self.request(
            "PATCH",
            f"/departments/{department_id}/manager",
            self.admin_token,
            payload=manager_payload(manager_id),
            expected=200
        )

    def create_task(
        self,
        token,
        department_id,
        assignee=None
    ):
        return self.request(
            "POST",
            "/tasks",
            token,
            payload=task_payload(
                department_id,
                assignee
            ),
            expected=201
        )

    def create_environment(self):
        environment = {}

        for label in ["A", "B", "C"]:
            department = self.create_department(
                f"audit_{label}"
            )

            manager = self.create_employee(
                department["id"],
                role="manager"
            )

            employee = self.create_employee(
                department["id"],
                role="employee"
            )

            self.assign_manager(
                department["id"],
                manager["id"]
            )

            environment[label] = {
                "department": department,
                "manager": manager,
                "employee": employee
            }

        return environment