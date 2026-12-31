"""Authentication service managing registration, login, and refresh token rotation."""

import uuid

import jwt
from fastapi import status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.models.user import User, UserRole
from app.repositories.user_repo import UserRepository
from app.schemas.auth import TokenResponse, UserResponse

_REFRESH_KEY_PREFIX = "auth:refresh:"


class AuthService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self._session = session
        self._redis = redis
        self._settings = settings
        self._users = UserRepository(session)

    def _refresh_key(self, jti: str) -> str:
        return f"{_REFRESH_KEY_PREFIX}{jti}"

    async def _issue_tokens(self, user: User) -> TokenResponse:
        access_token, _, expires_in = create_token(
            subject=str(user.id),
            role=user.role,
            token_type="access",
            settings=self._settings,
        )
        refresh_token, refresh_jti, refresh_ttl = create_token(
            subject=str(user.id),
            role=user.role,
            token_type="refresh",
            settings=self._settings,
        )
        await self._redis.set(self._refresh_key(refresh_jti), str(user.id), ex=refresh_ttl)
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=expires_in,
            user=UserResponse.model_validate(user),
        )

    async def register(self, *, email: str, full_name: str, password: str) -> TokenResponse:
        existing = await self._users.get_by_email(email)
        if existing is not None:
            raise AppError(
                "An account with this email already exists.",
                code="email_already_registered",
                status_code=status.HTTP_409_CONFLICT,
            )
        # Self-registration ALWAYS receives the least-privilege VIEWER role.
        user = await self._users.create(
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
            role=UserRole.VIEWER.value,
        )
        await self._users.get_or_create_default_project(user)
        await self._session.commit()
        return await self._issue_tokens(user)

    async def login(self, *, email: str, password: str) -> TokenResponse:
        user = await self._users.get_by_email(email)
        if user is None or not verify_password(password, user.password_hash):
            raise AppError(
                "Invalid email or password.",
                code="invalid_credentials",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.is_active:
            raise AppError(
                "This account has been deactivated.",
                code="account_inactive",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return await self._issue_tokens(user)

    async def refresh(self, *, refresh_token: str) -> TokenResponse:
        try:
            payload = decode_token(
                refresh_token, settings=self._settings, expected_type="refresh"
            )
        except jwt.PyJWTError as exc:
            raise AppError(
                "Invalid or expired refresh token.",
                code="invalid_refresh_token",
                status_code=status.HTTP_401_UNAUTHORIZED,
            ) from exc

        jti = str(payload["jti"])
        stored_user_id = await self._redis.getdel(self._refresh_key(jti))
        if not stored_user_id or stored_user_id != str(payload["sub"]):
            raise AppError(
                "Refresh token has been revoked or already used.",
                code="refresh_token_revoked",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        user = await self._users.get_by_id(uuid.UUID(stored_user_id))
        if user is None or not user.is_active:
            raise AppError(
                "User account not found or inactive.",
                code="account_inactive",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        return await self._issue_tokens(user)

    async def logout(self, *, refresh_token: str) -> None:
        try:
            payload = decode_token(
                refresh_token, settings=self._settings, expected_type="refresh"
            )
            await self._redis.delete(self._refresh_key(str(payload["jti"])))
        except jwt.PyJWTError:
            # Idempotent logout: invalid/already-expired tokens require no action
            return
