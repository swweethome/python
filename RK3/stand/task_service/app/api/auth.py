from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.schemas.auth import (
    LoginRequest,
    TokenResponse,
    UserResponse
)


def build_auth_router(auth_service):
    router = APIRouter(
        prefix="/auth",
        tags=["Авторизация"]
    )

    bearer = HTTPBearer(auto_error=False)

    def current_user(
        credentials: HTTPAuthorizationCredentials = Depends(bearer)
    ):
        if credentials is None:
            raise HTTPException(
                status_code=401,
                detail="Необходима авторизация",
                headers={"WWW-Authenticate": "Bearer"}
            )

        return auth_service.get_current_user(
            credentials.credentials
        )

    @router.post("/login", response_model=TokenResponse)
    def login(data: LoginRequest):
        return auth_service.login(
            data.login,
            data.password
        )

    @router.get("/me", response_model=UserResponse)
    def me(user=Depends(current_user)):
        return user

    return router, current_user