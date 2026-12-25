import json

import httpx
import pytest

from app.analysis.pipeline import analyze_label
from app.core.config import get_settings
from app.integrations import llm
from tests.conftest import BISCUIT_LABEL

GOOD = {
    "summary": "Not ideal. 28 g sugars per 100 g.",
    "positives": ["Some protein"],
    "concerns": ["Sugar"],
    "tips": ["a", "b", "c"],
}


@pytest.fixture
def ai(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "retired:free, busy:free ,good:free")
    get_settings.cache_clear()
    llm._cooldowns.clear()
    calls: list[dict] = []

    def install(responses: dict[str, httpx.Response]) -> list[dict]:
        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content)
            calls.append(body)
            return responses[body["model"]]

        llm._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        return calls

    yield install
    llm._client = None
    llm._cooldowns.clear()
    get_settings.cache_clear()


def completion(content: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


async def test_falls_back_through_models(ai) -> None:
    calls = ai(
        {
            "retired:free": httpx.Response(404, json={"error": {"message": "gone"}}),
            "busy:free": httpx.Response(429, json={"error": {"message": "slow down"}}),
            "good:free": completion("```json\n" + json.dumps(GOOD) + "\n```"),
        }
    )
    report = analyze_label(BISCUIT_LABEL)
    result = await llm.generate_ai_explanation(report, "general")
    assert result is not None and result.source == "ai" and result.model == "good:free"
    assert result.tips == ["a", "b", "c"]
    assert [c["model"] for c in calls] == ["retired:free", "busy:free", "good:free"]
    assert calls[0]["reasoning"] == {"enabled": False}  # OpenRouter: skip "thinking" tokens

    # Resting models are skipped on the next call.
    calls.clear()
    await llm.generate_ai_explanation(report, "general")
    assert [c["model"] for c in calls] == ["good:free"]


async def test_returns_none_when_every_model_fails(ai) -> None:
    ai(
        {
            "retired:free": httpx.Response(500),
            "busy:free": completion("I'm sorry, I can't help with that."),
            "good:free": completion(""),
        }
    )
    assert await llm.generate_ai_explanation(analyze_label(BISCUIT_LABEL), "general") is None


async def test_disabled_without_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "")
    get_settings.cache_clear()
    try:
        assert await llm.generate_ai_explanation(analyze_label(BISCUIT_LABEL), "general") is None
    finally:
        get_settings.cache_clear()
