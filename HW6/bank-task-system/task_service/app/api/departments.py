from fastapi import APIRouter, Depends

from app.schemas.directory import (
    DepartmentCreate,
    DepartmentResponse,
    ManagerAssign
)


def build_departments_router(service, current_user):
    router = APIRouter(
        prefix="/departments",
        tags=["Отделы"]
    )

    @router.get("", response_model=list[DepartmentResponse])
    def get_departments(user=Depends(current_user)):
        return service.get_departments(user)

    @router.post(
        "",
        status_code=201,
        response_model=DepartmentResponse
    )
    def create_department(
        data: DepartmentCreate,
        user=Depends(current_user)
    ):
        return service.create_department(data, user)

    @router.patch(
        "/{department_id}/manager",
        response_model=DepartmentResponse
    )
    def assign_manager(
        department_id: int,
        data: ManagerAssign,
        user=Depends(current_user)
    ):
        return service.assign_manager(
            department_id,
            data.manager_id,
            user
        )

    return router