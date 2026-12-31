"""Unit tests for password hashing, JWT validation, and register schema hardening."""

import jwt
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.schemas.auth import RegisterRequest


def test_argon2_password_hashing_and_verification() -> None:
    hashed = hash_password("Str0ng!Password#2026")
    assert hashed != "Str0ng!Password#2026"
    assert verify_password("Str0ng!Password#2026", hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_jwt_create_decode_and_type_enforcement(test_settings: Settings) -> None:
    token, jti, ttl = create_token(
        subject="00000000-0000-0000-0000-000000000001",
        role="viewer",
        token_type="access",
        settings=test_settings,
    )
    assert ttl > 0
    payload = decode_token(token, settings=test_settings, expected_type="access")
    assert payload["jti"] == jti
    assert payload["role"] == "viewer"

    with pytest.raises(jwt.InvalidTokenError):
        decode_token(token, settings=test_settings, expected_type="refresh")


def test_register_schema_forbids_role_injection() -> None:
    with pytest.raises(ValidationError):
        RegisterRequest(
            email="attacker@example.com",
            full_name="Mallory",
            password="ValidPassword123!",
            role="admin",  # type: ignore[call-arg]
        )
