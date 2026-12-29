"""Tests for Groq service configuration, request building, and error mapping."""

from __future__ import annotations

import pytest

from app.llm.groq_service import GroqLLMService, LLMServiceError


def test_gpt_oss_model_sets_reasoning_parameters() -> None:
    service = GroqLLMService(api_key="test", model="openai/gpt-oss-120b", reasoning_effort="high")
    kwargs = service._build_kwargs([{"role": "user", "content": "hello"}])
    assert kwargs["model"] == "openai/gpt-oss-120b"
    assert kwargs["reasoning_effort"] == "high"
    assert kwargs["include_reasoning"] is False
    assert kwargs["stream"] is True
    assert kwargs["max_completion_tokens"] == 1024


def test_non_gpt_oss_model_omits_reasoning_parameters() -> None:
    service = GroqLLMService(api_key="test", model="llama-3.3-70b-versatile")
    kwargs = service._build_kwargs([])
    assert "reasoning_effort" not in kwargs
    assert "include_reasoning" not in kwargs


@pytest.mark.asyncio
async def test_stream_chat_rejects_unconfigured_key() -> None:
    service = GroqLLMService(api_key="")
    with pytest.raises(LLMServiceError) as exc_info:
        await anext(service.stream_chat([{"role": "user", "content": "hello"}]))
    assert exc_info.value.error_code == "groq_not_configured"


@pytest.mark.asyncio
async def test_aclose_is_safe_when_client_was_never_created() -> None:
    service = GroqLLMService(api_key="test")
    await service.aclose()
    assert service._client is None
