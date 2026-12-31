"""Authentication endpoints: register, login, refresh, logout, me."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_active_redis, get_app_settings, get_current_user
from app.core.config import Settings
from app.core.database import get_db_session
from app.core.rate_limit import enforce_rate_limit
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    redis=Depends(get_active_redis),
    settings: Settings = Depends(get_app_settings),
) -> TokenResponse:
    await enforce_rate_limit(request, bucket="auth_register", limit_per_minute=20)
    service = AuthService(session, redis, settings)
    return await service.register(
        email=str(payload.email),
        full_name=payload.full_name,
        password=payload.password,
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    redis=Depends(get_active_redis),
    settings: Settings = Depends(get_app_settings),
) -> TokenResponse:
    await enforce_rate_limit(request, bucket="auth_login", limit_per_minute=30)
    service = AuthService(session, redis, settings)
    return await service.login(email=str(payload.email), password=payload.password)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_tokens(
    payload: RefreshRequest,
    session: AsyncSession = Depends(get_db_session),
    redis=Depends(get_active_redis),
    settings: Settings = Depends(get_app_settings),
) -> TokenResponse:
    service = AuthService(session, redis, settings)
    return await service.refresh(refresh_token=payload.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    payload: RefreshRequest,
    session: AsyncSession = Depends(get_db_session),
    redis=Depends(get_active_redis),
    settings: Settings = Depends(get_app_settings),
) -> None:
    service = AuthService(session, redis, settings)
    await service.logout(refresh_token=payload.refresh_token)


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)
