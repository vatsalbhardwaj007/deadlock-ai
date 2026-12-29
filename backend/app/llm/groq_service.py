"""Async Groq API streaming client with safe error handling and model checks."""

from __future__ import annotations

import logging
from typing import AsyncIterator, Dict, List, Protocol

from groq import (
    APIConnectionError,
    APIError,
    APIStatusError,
    APITimeoutError,
    AsyncGroq,
    AuthenticationError,
    RateLimitError,
)

logger = logging.getLogger(__name__)


class LLMServiceError(Exception):
    """Domain-level error carrying a safe user-facing message and error code."""

    def __init__(self, message: str, error_code: str = "llm_error") -> None:
        super().__init__(message)
        self.error_code = error_code


class StreamingLLMProvider(Protocol):
    """Protocol for streaming LLM providers (enables deterministic mocking in tests)."""

    @property
    def model(self) -> str: ...

    @property
    def is_configured(self) -> bool: ...

    def stream_chat(self, messages: List[Dict[str, str]]) -> AsyncIterator[str]: ...


class GroqLLMService:
    """Streams chat completions from the Groq API."""

    def __init__(
        self,
        api_key: str,
        model: str = "openai/gpt-oss-120b",
        temperature: float = 0.2,
        max_tokens: int = 1024,
        timeout_seconds: float = 45.0,
        reasoning_effort: str = "low",
    ) -> None:
        self._api_key = api_key.strip()
        self._model = model.strip()
        self._temperature = temperature
        self._max_tokens = max_tokens
        self._timeout_seconds = timeout_seconds
        self._reasoning_effort = reasoning_effort
        self._client: AsyncGroq | None = None

    @property
    def model(self) -> str:
        return self._model

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key) and self._api_key != "your_groq_api_key_here"

    def _get_client(self) -> AsyncGroq:
        if not self.is_configured:
            raise LLMServiceError(
                "Groq API key is not configured. Please set GROQ_API_KEY in your .env file and restart the backend.",
                error_code="groq_not_configured",
            )
        if self._client is None:
            self._client = AsyncGroq(
                api_key=self._api_key,
                timeout=self._timeout_seconds,
            )
        return self._client

    async def aclose(self) -> None:
        """Close the underlying async HTTP client, if it was created."""
        if self._client is not None:
            await self._client.close()
            self._client = None

    def _build_kwargs(self, messages: List[Dict[str, str]]) -> Dict:
        kwargs: Dict = {
            "model": self._model,
            "messages": messages,
            "temperature": self._temperature,
            "max_completion_tokens": self._max_tokens,
            "stream": True,
        }
        # OpenAI GPT-OSS reasoning models on Groq support low-latency non-chain-of-thought output
        if self._model.startswith("openai/gpt-oss"):
            kwargs["reasoning_effort"] = self._reasoning_effort
            kwargs["include_reasoning"] = False
        return kwargs

    async def stream_chat(self, messages: List[Dict[str, str]]) -> AsyncIterator[str]:
        """Yield text token deltas from Groq streaming chat completions."""
        client = self._get_client()
        kwargs = self._build_kwargs(messages)

        try:
            stream = await client.chat.completions.create(**kwargs)
            async for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta and delta.content:
                    yield delta.content
        except AuthenticationError as exc:
            logger.error("Groq authentication failed: %s", exc)
            raise LLMServiceError(
                "Groq authentication failed. Please verify that your GROQ_API_KEY is valid.",
                error_code="groq_auth_error",
            ) from exc
        except RateLimitError as exc:
            logger.warning("Groq rate limit hit: %s", exc)
            raise LLMServiceError(
                "Groq API rate limit reached. Please wait a moment and try again.",
                error_code="groq_rate_limit",
            ) from exc
        except APITimeoutError as exc:
            logger.warning("Groq API timed out: %s", exc)
            raise LLMServiceError(
                "The AI service took too long to respond. Please try again.",
                error_code="groq_timeout",
            ) from exc
        except APIConnectionError as exc:
            logger.error("Groq connection error: %s", exc)
            raise LLMServiceError(
                "Could not connect to the Groq API. Please check your internet connection.",
                error_code="groq_connection_error",
            ) from exc
        except APIStatusError as exc:
            logger.error("Groq status error %s: %s", exc.status_code, exc.message)
            if exc.status_code == 404:
                raise LLMServiceError(
                    f"Configured Groq model '{self._model}' is unavailable or deprecated. "
                    "Please update GROQ_MODEL in your .env file (recommended: openai/gpt-oss-120b).",
                    error_code="groq_model_unavailable",
                ) from exc
            raise LLMServiceError(
                "The Groq AI service returned an error. Please try again shortly.",
                error_code="groq_api_error",
            ) from exc
        except APIError as exc:
            logger.error("Groq API error: %s", exc)
            raise LLMServiceError(
                "An error occurred while generating the AI response. Please try again.",
                error_code="groq_api_error",
            ) from exc
        except LLMServiceError:
            raise
        except Exception as exc:
            logger.exception("Unexpected error during Groq streaming.")
            raise LLMServiceError(
                "An unexpected error occurred while communicating with the AI service.",
                error_code="groq_unexpected_error",
            ) from exc
