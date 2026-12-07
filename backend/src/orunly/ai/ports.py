"""LLM provider protocol (AI-01)."""

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: str
    content: str


class LLMProvider(Protocol):
    @property
    def model_name(self) -> str: ...

    def stream_chat(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[dict[str, Any]] = (),
    ) -> AsyncIterator[str]: ...
