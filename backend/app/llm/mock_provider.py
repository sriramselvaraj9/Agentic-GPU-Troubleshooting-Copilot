"""Deterministic mock LLM provider for offline dev and reproducible testing.

Never fabricates real benchmark metrics or model token billing.
"""

import json
import time
from typing import Any, TypeVar

from pydantic import BaseModel

from app.llm.base import LLMProvider, LLMResponse, LLMUsage

T = TypeVar("T", bound=BaseModel)


class MockLLMProvider(LLMProvider):
    """Rule-backed deterministic LLM provider requiring no external API keys."""

    def __init__(self, model: str = "mock-gpu-copilot-v1") -> None:
        self._model = model

    @property
    def provider_name(self) -> str:
        return "mock"

    @property
    def model_name(self) -> str:
        return self._model

    async def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float | None = None,
    ) -> LLMResponse:
        start = time.perf_counter()
        lower = user_prompt.lower()
        if "out of memory" in lower or "cuda oom" in lower:
            text = (
                "[MOCK LLM] Detected likely CUDA out-of-memory pattern. "
                "Verify batch size, precision (bf16/fp16), gradient checkpointing, "
                "and PyTorch allocator fragmentation (PYTORCH_CUDA_ALLOC_CONF)."
            )
        elif "low" in lower and "utilization" in lower:
            text = (
                "[MOCK LLM] Low GPU utilization often indicates host/data-loading bottlenecks. "
                "Inspect DataLoader num_workers, pin_memory, prefetch_factor, and storage I/O."
            )
        elif "modulenotfounderror" in lower or "importerror" in lower:
            text = (
                "[MOCK LLM] Detected missing Python dependency. "
                "Pin and install the missing package in the workload image/environment."
            )
        else:
            text = (
                "[MOCK LLM] Analysis completed in offline deterministic mock mode. "
                "Configure LLM_PROVIDER=openai_compatible for live model reasoning."
            )
        return LLMResponse(
            content=text,
            model=self._model,
            provider=self.provider_name,
            latency_ms=round((time.perf_counter() - start) * 1000, 2),
            usage=LLMUsage(
                prompt_tokens=None,
                completion_tokens=None,
                total_tokens=None,
                is_mock=True,
            ),
        )

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float | None = None,
    ) -> tuple[T, LLMUsage]:
        # Callers pass deterministic fallback JSON inside user prompt marker when needed,
        # otherwise synthesize a minimal valid instance from schema defaults.
        marker = "MOCK_PAYLOAD_JSON:"
        if marker in user_prompt:
            raw_json = user_prompt.split(marker, 1)[1].strip()
            if raw_json.startswith("```"):
                raw_json = raw_json.strip("`").removeprefix("json").strip()
            data = json.loads(raw_json)
            return response_model.model_validate(data), LLMUsage(is_mock=True)

        schema = response_model.model_json_schema()
        payload: dict[str, Any] = {}
        for field_name, field_info in schema.get("properties", {}).items():
            if "default" in field_info:
                payload[field_name] = field_info["default"]
            elif field_name in schema.get("required", []):
                ftype = field_info.get("type")
                if ftype == "string":
                    payload[field_name] = "[MOCK] Deterministic placeholder summary"
                elif ftype == "boolean":
                    payload[field_name] = False
                elif ftype == "integer":
                    payload[field_name] = 0
                elif ftype == "number":
                    payload[field_name] = 0.0
                elif ftype == "array":
                    payload[field_name] = []
                elif ftype == "object":
                    payload[field_name] = {}
        return response_model.model_validate(payload), LLMUsage(is_mock=True)
