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
    app_version: str = Field(default="0.2.0")
    app_env: Literal["development", "testing", "production"] = Field(default="development")
    debug: bool = Field(default=False)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(default="INFO")
    api_v1_prefix: str = Field(default="/api/v1")
    cors_origins: str = Field(default="http://localhost:3000,http://127.0.0.1:3000")

    # Provider modes (defaults require no paid API keys or GPU hardware)
    llm_provider: Literal["mock", "openai_compatible"] = Field(default="mock")
    gpu_provider: Literal["simulated", "nvml"] = Field(default="simulated")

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

    # Auth & Security
    jwt_secret_key: str = Field(
        default="dev-only-change-this-secret-key-min-32-chars-gpu-copilot",
        min_length=16,
    )
    jwt_algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=90)
    rate_limit_requests_per_minute: int = Field(default=120, ge=1, le=10000)

    # Simulation & GPU estimator defaults
    simulation_seed: int = Field(default=42)
    simulation_gpu_count: int = Field(default=6, ge=1, le=64)
    default_vram_safety_margin_pct: float = Field(default=20.0, ge=0.0, le=100.0)

    # LLM configuration (mock default requires zero API keys)
    llm_model: str = Field(default="mock-gpu-copilot-v1")
    llm_base_url: str = Field(default="http://localhost:11434/v1")
    llm_api_key: str | None = Field(default=None)
    llm_timeout_seconds: float = Field(default=30.0, gt=0.5, le=300.0)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    llm_temperature: float = Field(default=0.1, ge=0.0, le=2.0)
    llm_max_tokens: int = Field(default=220, ge=16, le=4096)

    # RAG & Knowledge Base
    qdrant_collection: str = Field(default="gpu_copilot_knowledge")
    embedding_provider: Literal["token_hash", "sentence_transformers"] = Field(default="token_hash")
    embedding_model: str = Field(default="all-MiniLM-L6-v2")
    rag_chunk_size: int = Field(default=700, ge=100, le=4000)
    rag_chunk_overlap: int = Field(default=120, ge=0, le=1000)
    rag_top_k: int = Field(default=5, ge=1, le=20)
    rag_min_relevance_score: float = Field(default=0.18, ge=0.0, le=1.0)
    max_upload_size_mb: int = Field(default=15, ge=1, le=100)

    # Agent & safe execution controls
    agent_max_iterations: int = Field(default=12, ge=3, le=30)
    agent_max_retries: int = Field(default=2, ge=0, le=5)
    execution_command_timeout_seconds: float = Field(default=15.0, gt=0.5, le=120.0)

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
