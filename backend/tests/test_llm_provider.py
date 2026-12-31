"""Unit tests for LLM provider abstraction (mock + OpenAI-compatible mocked HTTP)."""

import httpx
import pytest
from pydantic import BaseModel

from app.llm.mock_provider import MockLLMProvider
from app.llm.openai_provider import OpenAICompatibleProvider


class SampleStructuredOutput(BaseModel):
    summary: str
    severity: str = "low"


async def test_mock_llm_generate_and_structured_output() -> None:
    provider = MockLLMProvider()
    res = await provider.generate(
        system_prompt="You are GPU Copilot",
        user_prompt="torch.OutOfMemoryError: CUDA out of memory",
    )
    assert res.provider == "mock"
    assert res.usage.is_mock is True
    assert "CUDA out-of-memory" in res.content

    structured, usage = await provider.generate_structured(
        system_prompt="system",
        user_prompt='MOCK_PAYLOAD_JSON: {"summary": "OOM detected", "severity": "high"}',
        response_model=SampleStructuredOutput,
    )
    assert structured.summary == "OOM detected"
    assert structured.severity == "high"
    assert usage.is_mock is True


async def test_openai_compatible_provider_parses_structured_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    class FakeAsyncClient:
        def __init__(self, timeout: float) -> None:
            captured["timeout"] = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, url: str, headers: dict[str, str], json: dict[str, object]):
            captured["url"] = url
            captured["headers"] = headers
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "content": (
                                    '{"summary": "DataLoader bottleneck", "severity": "medium"}'
                                )
                            }
                        }
                    ],
                    "usage": {"prompt_tokens": 120, "completion_tokens": 25, "total_tokens": 145},
                },
                request=httpx.Request("POST", url),
            )

    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)

    provider = OpenAICompatibleProvider(
        base_url="http://fake-ollama:11434/v1",
        model="qwen2.5:7b",
        api_key="sk-test",
        timeout_seconds=12.0,
        max_retries=1,
    )
    out, usage = await provider.generate_structured(
        system_prompt="sys",
        user_prompt="usr",
        response_model=SampleStructuredOutput,
    )
    assert out.summary == "DataLoader bottleneck"
    assert out.severity == "medium"
    assert usage.total_tokens == 145
    assert usage.is_mock is False
    assert captured["url"] == "http://fake-ollama:11434/v1/chat/completions"
    assert captured["timeout"] == 12.0


async def test_openai_compatible_provider_retries_and_raises_on_bad_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempts = 0

    class FailingClient:
        def __init__(self, timeout: float) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, url: str, headers: dict[str, str], json: dict[str, object]):
            nonlocal attempts
            attempts += 1
            return httpx.Response(503, text="unavailable", request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "AsyncClient", FailingClient)

    provider = OpenAICompatibleProvider(
        base_url="http://fake:11434/v1",
        model="test",
        max_retries=1,
    )
    with pytest.raises(RuntimeError, match="failed after 2 attempts"):
        await provider.generate(system_prompt="s", user_prompt="u")
    assert attempts == 2
