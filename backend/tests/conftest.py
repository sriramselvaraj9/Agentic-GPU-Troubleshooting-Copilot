"""Shared pytest fixtures for Phase 1 tests."""

import pytest

from app.core.config import Settings


@pytest.fixture
def test_settings() -> Settings:
    """Isolated deterministic settings for unit tests."""
    return Settings(
        app_name="GPU Copilot Test",
        app_version="0.1.0-test",
        app_env="testing",
        debug=False,
        log_level="WARNING",
        llm_provider="mock",
        gpu_provider="simulated",
        cors_origins="http://localhost:3000, http://example.com",
        qdrant_api_key="   ",
    )
