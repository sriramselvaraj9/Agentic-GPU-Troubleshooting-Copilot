"""OpenAI-compatible LLM provider (works with OpenAI, Ollama, vLLM, Groq, etc.)."""

import asyncio
import json
import time
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.llm.base import LLMProvider, LLMResponse, LLMUsage

T = TypeVar("T", bound=BaseModel)


class OpenAICompatibleProvider(LLMProvider):
    """HTTP client targeting any /v1/chat/completions compatible endpoint."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str | None = None,
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
        default_temperature: float = 0.1,
        max_tokens: int = 220,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._api_key = api_key
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        self._default_temperature = default_temperature
        self._max_tokens = max_tokens

    @property
    def provider_name(self) -> str:
        return "openai_compatible"

    @property
    def model_name(self) -> str:
        return self._model

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    async def _post_chat(self, payload: dict[str, Any]) -> tuple[str, LLMUsage, float]:
        url = f"{self._base_url}/chat/completions"
        last_exc: Exception | None = None

        for attempt in range(self._max_retries + 1):
            start = time.perf_counter()
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    response = await client.post(url, headers=self._headers(), json=payload)
                response.raise_for_status()
                body = response.json()
                content = str(body["choices"][0]["message"]["content"])
                usage_raw = body.get("usage") or {}
                usage = LLMUsage(
                    prompt_tokens=usage_raw.get("prompt_tokens"),
                    completion_tokens=usage_raw.get("completion_tokens"),
                    total_tokens=usage_raw.get("total_tokens"),
                    is_mock=False,
                )
                latency_ms = round((time.perf_counter() - start) * 1000, 2)
                return content, usage, latency_ms
            except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
                last_exc = exc
                if attempt < self._max_retries:
                    await asyncio.sleep(0.5 * (2**attempt))

        raise RuntimeError(
            f"OpenAI-compatible LLM request failed after {self._max_retries + 1} attempts: "
            f"{last_exc}"
        )

    async def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float | None = None,
    ) -> LLMResponse:
        payload = {
            "model": self._model,
            "temperature": self._default_temperature if temperature is None else temperature,
            "max_tokens": self._max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        content, usage, latency_ms = await self._post_chat(payload)
        return LLMResponse(
            content=content,
            model=self._model,
            provider=self.provider_name,
            latency_ms=latency_ms,
            usage=usage,
        )

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float | None = None,
    ) -> tuple[T, LLMUsage]:
        schema_json = json.dumps(response_model.model_json_schema())
        sys_prompt = (
            f"{system_prompt}\nRespond ONLY with valid JSON matching this schema:\n{schema_json}"
        )
        payload = {
            "model": self._model,
            "temperature": self._default_temperature if temperature is None else temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        content, usage, _ = await self._post_chat(payload)
        cleaned = content.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`").removeprefix("json").strip()
        try:
            return response_model.model_validate_json(cleaned), usage
        except ValidationError as exc:
            raise RuntimeError(
                f"LLM returned invalid JSON for {response_model.__name__}: {exc}"
            ) from exc
