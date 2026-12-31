"""Unit tests for configuration parsing."""

from app.core.config import Settings


def test_cors_origins_parsing(test_settings: Settings) -> None:
    assert test_settings.cors_origins_list == [
        "http://localhost:3000",
        "http://example.com",
    ]


def test_default_provider_flags(test_settings: Settings) -> None:
    assert test_settings.llm_provider == "mock"
    assert test_settings.gpu_provider == "simulated"
    assert test_settings.is_simulated_gpu is True


def test_blank_qdrant_api_key_normalized_to_none(test_settings: Settings) -> None:
    assert test_settings.normalized_qdrant_api_key is None


def test_non_simulated_gpu_flag() -> None:
    settings = Settings(gpu_provider="nvml")
    assert settings.is_simulated_gpu is False
