"""Tests for the grounded AI advisor, tool calling loop, and graceful degradation."""

from pathlib import Path
from typing import Any

import httpx
import pytest

from orunly.ai.providers import ChatCompletionResult, ToolCallRequest
from orunly.api.app import create_app
from orunly.core.config import Settings
from orunly.geo.geocoder import GeocodeHit


class _FakeGeocoder:
    async def search(self, query: str, limit: int = 5) -> list[GeocodeHit]:
        del query, limit
        return [GeocodeHit("TUM, Arcisstraße, München", 48.1497, 11.5677)]


class _ToolCallingFakeLLM:
    def __init__(self) -> None:
        self.calls = 0

    @property
    def model_name(self) -> str:
        return "fake-gemini"

    @property
    def is_configured(self) -> bool:
        return True

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> ChatCompletionResult:
        del messages, tools
        self.calls += 1
        if self.calls == 1:
            return ChatCompletionResult(
                content=None,
                tool_calls=(
                    ToolCallRequest(
                        id="call_1",
                        name="get_region_metrics",
                        arguments_json='{"region_id": "de-by-munich-sb03"}',
                    ),
                ),
            )
        return ChatCompletionResult(
            content="Maxvorstadt has strong transit and walkable amenities (source: mvv_gtfs).",
            tool_calls=(),
        )


@pytest.mark.asyncio
async def test_ai_chat_executes_tool_calling_and_cites_sources(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data", log_dir=tmp_path / "logs")
    fake_llm = _ToolCallingFakeLLM()
    app = create_app(settings=settings, geocoder=_FakeGeocoder(), llm=fake_llm)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.post(
            "/api/v1/ai/chat",
            json={"question": "Tell me about Maxvorstadt", "locale": "en"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["mode"] == "llm"
        assert "get_region_metrics" in body["tools_used"]
        assert "mvv_gtfs" in body["cited_sources"]
        assert body["disclaimer"]
        assert fake_llm.calls == 2


@pytest.mark.asyncio
async def test_ai_chat_graceful_fallback_without_api_key(tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "data",
        log_dir=tmp_path / "logs",
        gemini_api_key="",
        llm_provider="gemini",
    )
    app = create_app(settings=settings, geocoder=_FakeGeocoder())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.post(
            "/api/v1/ai/chat",
            json={"question": "Best family district under 18 EUR", "locale": "en"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["mode"] == "grounded_fallback"
        assert body["degraded_reason"] == "api_key_not_configured"
        assert "rank_regions_by_profile" in body["tools_used"]
        assert len(body["cited_sources"]) > 0
