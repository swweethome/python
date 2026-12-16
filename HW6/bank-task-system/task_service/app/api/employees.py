from fastapi import APIRouter, Depends

from app.schemas.directory import (
    EmployeeCreate,
    EmployeeResponse,
    EmployeeState
)


def build_employees_router(service, current_user):
    router = APIRouter(
        prefix="/employees",
        tags=["Сотрудники"]
    )

    @router.get("", response_model=list[EmployeeResponse])
    def get_employees(
        department_id: int | None = None,
        user=Depends(current_user)
    ):
        return service.get_employees(
            user,
            department_id
        )

    @router.post(
        "",
        status_code=201,
        response_model=EmployeeResponse
    )
    def create_employee(
        data: EmployeeCreate,
        user=Depends(current_user)
    ):
        return service.create_employee(data, user)

    @router.patch(
        "/{employee_id}/state",
        response_model=EmployeeResponse
    )
    def set_employee_state(
        employee_id: int,
        data: EmployeeState,
        user=Depends(current_user)
    ):
        return service.set_employee_state(
            employee_id,
            data.is_active,
            user
        )

    return router