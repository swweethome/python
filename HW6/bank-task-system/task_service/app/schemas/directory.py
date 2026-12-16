from enum import Enum

from pydantic import BaseModel, Field


class Role(str, Enum):
    ADMIN = "admin"
    MANAGER = "manager"
    EMPLOYEE = "employee"


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    code: str = Field(
        min_length=2,
        max_length=20,
        pattern=r"^[A-Za-z][A-Za-z0-9_-]*$"
    )


class DepartmentResponse(BaseModel):
    id: int
    name: str
    code: str
    manager_id: int | None = None


class EmployeeCreate(BaseModel):
    login: str = Field(
        min_length=3,
        max_length=50,
        pattern=r"^[A-Za-z][A-Za-z0-9_.-]*$"
    )
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    department_id: int = Field(gt=0)
    role: Role = Role.EMPLOYEE


class EmployeeResponse(BaseModel):
    id: int
    login: str
    full_name: str
    department_id: int
    role: Role
    is_active: bool


class ManagerAssign(BaseModel):
    manager_id: int = Field(gt=0)


class EmployeeState(BaseModel):
    is_active: bool