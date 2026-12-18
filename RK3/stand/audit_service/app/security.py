import secrets

import httpx
import jwt

from fastapi import Header, HTTPException, Depends
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from app.config import (
    SERVICE_API_KEY,
    JWT_SECRET,
    JWT_ALGORITHM,
    TASK_URL,
    HTTP_TIMEOUT
)


bearer = HTTPBearer(auto_error=False)


def verify_service_token(
    x_service_token: str | None = Header(default=None)
):
    if not x_service_token or not secrets.compare_digest(
        x_service_token, SERVICE_API_KEY
    ):
        raise HTTPException(
            status_code=403,
            detail="Недействительный межсервисный токен"
        )


async def require_admin(
    credentials: HTTPAuthorizationCredentials = Depends(bearer)
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Необходима авторизация",
            headers={"WWW-Authenticate": "Bearer"}
        )

    token = credentials.credentials

    try:
        jwt.decode(
            token,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "exp", "iat"]}
        )

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Недействительный или просроченный токен"
        )

    try:
        async with httpx.AsyncClient(
            timeout=HTTP_TIMEOUT
        ) as client:
            response = await client.get(
                TASK_URL.rstrip("/") + "/auth/me",
                headers={
                    "Authorization": f"Bearer {token}"
                }
            )

    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Сервис авторизации недоступен"
        )

    if response.status_code in (401, 403):
        raise HTTPException(
            status_code=response.status_code,
            detail="Доступ запрещён"
        )

    if response.status_code != 200:
        raise HTTPException(
            status_code=503,
            detail="Не удалось проверить полномочия"
        )

    user = response.json()

    if not user["is_active"] or user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Просмотр аудита доступен только администратору"
        )

    return user