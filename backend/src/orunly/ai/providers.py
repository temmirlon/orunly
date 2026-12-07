"""OpenAI-compatible LLM providers for Gemini and Ollama (AI-01, AI-02)."""

from dataclasses import dataclass
from typing import Any, Protocol, cast

import httpx

from orunly.core.constants import HTTP_TIMEOUT_SECONDS, USER_AGENT

GEMINI_OPENAI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"


@dataclass(frozen=True, slots=True)
class ToolCallRequest:
    id: str
    name: str
    arguments_json: str


@dataclass(frozen=True, slots=True)
class ChatCompletionResult:
    content: str | None
    tool_calls: tuple[ToolCallRequest, ...]
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


class ToolCapableLLM(Protocol):
    @property
    def model_name(self) -> str: ...

    @property
    def is_configured(self) -> bool: ...

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> ChatCompletionResult: ...


class OpenAICompatibleProvider:
    """Shared HTTP client for Gemini's OpenAI endpoint and local Ollama."""

    def __init__(
        self,
        *,
        endpoint: str,
        model: str,
        api_key: str = "",
        require_api_key: bool = True,
    ) -> None:
        self._endpoint = endpoint
        self._model = model
        self._api_key = api_key
        self._require_api_key = require_api_key

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key) if self._require_api_key else bool(self._endpoint)

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> ChatCompletionResult:
        headers: dict[str, str] = {"User-Agent": USER_AGENT}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        payload: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": 0.2,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        async with httpx.AsyncClient(
            timeout=HTTP_TIMEOUT_SECONDS,
            headers=headers,
        ) as client:
            resp = await client.post(self._endpoint, json=payload)
            resp.raise_for_status()
            body = cast(dict[str, Any], resp.json())

        choices = cast(list[dict[str, Any]], body.get("choices") or [])
        if not choices:
            return ChatCompletionResult(content="", tool_calls=())

        message = cast(dict[str, Any], choices[0].get("message") or {})
        raw_calls = cast(list[dict[str, Any]], message.get("tool_calls") or [])
        parsed_calls: list[ToolCallRequest] = []
        for tc in raw_calls:
            fn = cast(dict[str, Any], tc.get("function") or {})
            parsed_calls.append(
                ToolCallRequest(
                    id=str(tc.get("id") or "call_1"),
                    name=str(fn.get("name") or ""),
                    arguments_json=str(fn.get("arguments") or "{}"),
                )
            )
        usage = cast(dict[str, Any], body.get("usage") or {})
        return ChatCompletionResult(
            content=cast(str | None, message.get("content")),
            tool_calls=tuple(parsed_calls),
            prompt_tokens=cast(int | None, usage.get("prompt_tokens")),
            completion_tokens=cast(int | None, usage.get("completion_tokens")),
        )


def build_gemini_provider(api_key: str, model: str) -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(
        endpoint=GEMINI_OPENAI_ENDPOINT,
        model=model,
        api_key=api_key,
        require_api_key=True,
    )


def build_ollama_provider(base_url: str, model: str) -> OpenAICompatibleProvider:
    endpoint = f"{base_url.rstrip('/')}/v1/chat/completions"
    return OpenAICompatibleProvider(
        endpoint=endpoint,
        model=model,
        api_key="",
        require_api_key=False,
    )
