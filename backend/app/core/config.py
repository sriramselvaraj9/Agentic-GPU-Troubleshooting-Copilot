"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings validated at startup."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application metadata
    app_name: str = Field(default="GPU Copilot")
    app_version: str = Field(default="0.1.0")
    app_env: Literal["development", "testing", "production"] = Field(default="development")
    debug: bool = Field(default=False)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(default="INFO")
    api_v1_prefix: str = Field(default="/api/v1")
    cors_origins: str = Field(default="http://localhost:3000,http://127.0.0.1:3000")

    # Provider modes (Phase 1 defaults require no paid API keys or GPU hardware)
    llm_provider: Literal["mock", "ollama", "openai", "anthropic", "gemini"] = Field(default="mock")
    gpu_provider: Literal["simulated", "nvml", "cloud"] = Field(default="simulated")

    # PostgreSQL
    database_url: str = Field(
        default="postgresql+asyncpg://gpucopilot:gpucopilot_dev_change_me@localhost:5432/gpucopilot"
    )

    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0")

    # Qdrant
    qdrant_url: str = Field(default="http://localhost:6333")
    qdrant_api_key: str | None = Field(default=None)

    # Probes
    healthcheck_timeout_seconds: float = Field(default=3.0, gt=0.1, le=30.0)

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_simulated_gpu(self) -> bool:
        """Flag whether GPU telemetry comes from the simulator."""
        return self.gpu_provider == "simulated"

    @property
    def normalized_qdrant_api_key(self) -> str | None:
        """Treat blank API key env values as None."""
        if not self.qdrant_api_key:
            return None
        stripped = self.qdrant_api_key.strip()
        return stripped or None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
