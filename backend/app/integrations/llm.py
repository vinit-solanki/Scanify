"""AI explanations through any OpenAI-compatible chat API (OpenRouter by default).

The model only *narrates* the deterministic report; it never computes scores. Output is
validated JSON, and any failure falls back to the rule-based explanation.
"""

from __future__ import annotations

import json
import logging
import re
import time
from datetime import UTC, datetime

import httpx

from app.analysis.models import AnalysisReport, Explanation, Mode
from app.analysis.scoring import mode_label
from app.core.config import get_settings

logger = logging.getLogger(__name__)

_client: httpx.AsyncClient | None = None
_cooldowns: dict[str, float] = {}  # model -> monotonic time it may be retried

SYSTEM_PROMPT = (
    "You are Scanify's nutrition assistant. You explain packaged-food analyses in clear, friendly, "
    "non-alarmist language for shoppers. Use ONLY the facts provided. Never invent values, never "
    "diagnose or give medical treatment advice, and never change the score. Reply with JSON only."
)


def get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=get_settings().llm_timeout_seconds)
    return _client


async def close_client() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
    _client = None


def _facts(report: AnalysisReport, mode: Mode) -> dict:
    s = report.scores[mode]
    n = {k: v for k, v in report.nutrition.per_100g.model_dump().items() if v is not None}
    return {
        "mode": mode_label(mode),
        "score": s.value,
        "category": s.category,
        "verdict": s.verdict,
        "basis": "per 100 ml" if report.nutrition.is_liquid else "per 100 g",
        "nutrition": n,
        "serving_size": report.nutrition.serving_size_text,
        "nutri_score": report.nutri_score.grade if report.nutri_score else None,
        "processing": report.processing.label,
        "score_factors": [{"label": f.label, "impact": f.impact, "detail": f.detail} for f in s.factors],
        "ingredients": [i.name for i in report.ingredients.items[:15]],
        "added_sugars": report.added_sugars,
        "additives": [f"{a.name} ({a.code})" + (f" - {a.note}" if a.note else "") for a in report.additives[:10]],
        "allergens": [a.label for a in report.allergens.contains],
        "may_contain": [a.label for a in report.allergens.may_contain],
        "user_allergen_alerts": report.allergens.alerts,
        "diet_alert": report.diet.alert,
        "data_confidence": report.confidence.level,
        "missing_data": report.confidence.missing,
    }


def _prompt(report: AnalysisReport, mode: Mode) -> str:
    return (
        "Explain this food-label analysis for someone following the "
        f"'{mode_label(mode)}' goal.\n\nFACTS:\n{json.dumps(_facts(report, mode), ensure_ascii=False)}\n\n"
        'Return JSON: {"summary": string (2-3 sentences, start with the verdict, cite 1-2 concrete numbers), '
        '"positives": [2-4 short strings with evidence], "concerns": [2-5 short strings with evidence], '
        '"tips": [exactly 3 practical, specific suggestions for this goal]}. '
        "If data is missing, say so in the summary. Keep each list item under 25 words."
    )


def _parse(content: str) -> dict | None:
    match = re.search(r"\{.*\}", content, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("summary"), str):
        return None
    return data


def _clean_list(value: object, limit: int) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(v).strip()[:240] for v in value if str(v).strip()][:limit]


def _available_models() -> list[str]:
    now = time.monotonic()
    return [m for m in get_settings().llm_models if _cooldowns.get(m, 0) <= now]


async def _complete(model: str, prompt: str) -> str | None:
    """One chat completion. Returns the content, or ``None`` to move on to the next model."""
    settings = get_settings()
    headers = {
        "Authorization": f"Bearer {settings.llm_api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": settings.frontend_url,
        "X-Title": settings.app_name,
    }
    payload: dict = {
        "model": model,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}],
        "temperature": 0.3,
        "max_tokens": 900,
        "response_format": {"type": "json_object"},
    }
    if "openrouter.ai" in settings.llm_base_url:
        # Many free models "think" first and can spend the whole token budget doing it.
        # The narration is simple, so ask OpenRouter to skip reasoning.
        payload["reasoning"] = {"enabled": False}
    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    resp = await get_client().post(url, headers=headers, json=payload)
    if resp.status_code == 400 and "response_format" in resp.text:
        payload.pop("response_format")
        resp = await get_client().post(url, headers=headers, json=payload)
    if resp.status_code in (402, 429):
        # Free models are rate limited per minute/day; rest this one and try the next.
        _cooldowns[model] = time.monotonic() + settings.llm_cooldown_seconds
        logger.warning(
            "LLM %s is rate limited (%s); resting it for %ss", model, resp.status_code, settings.llm_cooldown_seconds
        )
        return None
    if resp.status_code == 404:
        # Model retired or renamed (common with free models): skip it for an hour.
        _cooldowns[model] = time.monotonic() + 3600
        logger.warning("LLM %s is unavailable (404); skipping it for an hour", model)
        return None
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"] or ""


async def generate_ai_explanation(report: AnalysisReport, mode: Mode) -> Explanation | None:
    """Return an AI explanation, or ``None`` when AI is disabled or every model is unavailable.

    ``LLM_MODEL`` may list several comma-separated models; they are tried in order, which
    keeps free-tier models usable when one is rate limited or retired.
    """
    if not get_settings().llm_enabled:
        return None
    prompt = _prompt(report, mode)
    for model in _available_models():
        try:
            content = await _complete(model, prompt)
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            logger.warning("LLM %s call failed: %s", model, exc)
            continue
        if content is None:
            continue
        data = _parse(content)
        if not data:
            logger.warning("LLM %s returned unparseable output", model)
            continue
        return Explanation(
            status="ready",
            source="ai",
            summary=data["summary"].strip()[:800],
            positives=_clean_list(data.get("positives"), 4),
            concerns=_clean_list(data.get("concerns"), 5),
            tips=_clean_list(data.get("tips"), 3),
            model=model,
            generated_at=datetime.now(UTC),
        )
    return None
