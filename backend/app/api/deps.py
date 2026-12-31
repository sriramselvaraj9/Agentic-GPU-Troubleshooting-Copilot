"""Shared FastAPI dependencies for auth, RBAC, DB session, and providers."""

import uuid
from collections.abc import Callable

import jwt
from fastapi import Depends, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.database import get_db_session
from app.core.exceptions import AppError
from app.core.redis_client import get_redis_client
from app.core.security import decode_token
from app.infrastructure.factory import get_gpu_provider
from app.infrastructure.gpu_provider import GPUProvider
from app.models.user import User, UserRole
from app.repositories.user_repo import UserRepository

_bearer_scheme = HTTPBearer(auto_error=False)


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_active_gpu_provider(request: Request) -> GPUProvider:
    override = getattr(request.app.state, "gpu_provider", None)
    if override is not None:
        return override
    return get_gpu_provider(request.app.state.settings)


def get_active_redis(request: Request):
    override = getattr(request.app.state, "redis_client", None)
    if override is not None:
        return override
    return get_redis_client(request.app.state.settings)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> User:
    if credentials is None:
        raise AppError(
            "Authentication required.",
            code="missing_auth_token",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    try:
        payload = decode_token(
            credentials.credentials, settings=settings, expected_type="access"
        )
        user_id = uuid.UUID(str(payload["sub"]))
    except (jwt.PyJWTError, ValueError) as exc:
        raise AppError(
            "Invalid or expired access token.",
            code="invalid_access_token",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    user = await UserRepository(session).get_by_id(user_id)
    if user is None or not user.is_active:
        raise AppError(
            "Authenticated user not found or inactive.",
            code="user_inactive",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return user


def require_roles(*allowed_roles: UserRole) -> Callable[..., User]:
    allowed = {role.value for role in allowed_roles}

    async def _check_role(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            raise AppError(
                "You do not have permission to perform this action.",
                code="forbidden",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return current_user

    return _check_role
