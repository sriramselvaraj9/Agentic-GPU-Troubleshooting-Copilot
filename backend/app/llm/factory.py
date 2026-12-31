"""Factory selecting the configured LLMProvider."""

from app.core.config import Settings, get_settings
from app.llm.base import LLMProvider
from app.llm.mock_provider import MockLLMProvider
from app.llm.openai_provider import OpenAICompatibleProvider


def get_llm_provider(settings: Settings | None = None) -> LLMProvider:
    cfg = settings or get_settings()
    if cfg.llm_provider == "openai_compatible":
        return OpenAICompatibleProvider(
            base_url=cfg.llm_base_url,
            model=cfg.llm_model,
            api_key=cfg.llm_api_key.strip() if cfg.llm_api_key else None,
            timeout_seconds=cfg.llm_timeout_seconds,
            max_retries=cfg.llm_max_retries,
            default_temperature=cfg.llm_temperature,
            max_tokens=cfg.llm_max_tokens,
        )
    return MockLLMProvider(model=cfg.llm_model)
