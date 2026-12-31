"""Shared LLM provider contract, metadata, and retry helpers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True, slots=True)
class LLMUsage:
    """Token accounting returned by an LLM provider when supported."""

    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    is_mock: bool = False


@dataclass(frozen=True, slots=True)
class LLMResponse:
    """Raw text response plus provider metadata."""

    content: str
    model: str
    provider: str
    latency_ms: float
    usage: LLMUsage


class LLMProvider(ABC):
    """Configurable LLM backend supporting plain text and structured Pydantic outputs."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Identifier such as 'mock' or 'openai_compatible'."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Configured model identifier."""

    @abstractmethod
    async def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float | None = None,
    ) -> LLMResponse:
        """Generate a text completion."""

    @abstractmethod
    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float | None = None,
    ) -> tuple[T, LLMUsage]:
        """Generate and validate a structured Pydantic output."""
