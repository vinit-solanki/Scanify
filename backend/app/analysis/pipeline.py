"""End-to-end label analysis: text in, ``AnalysisReport`` out. Pure and synchronous."""

from __future__ import annotations

from app.analysis import detect
from app.analysis.confidence import assess_confidence
from app.analysis.ingredients import flatten, parse_ingredients
from app.analysis.knowledge import ingredients_kb as kb
from app.analysis.models import MODES, AnalysisProfile, AnalysisReport, Mode
from app.analysis.nutriscore import compute_nutri_score
from app.analysis.nutrition import parse_nutrition
from app.analysis.scoring import ScoringInput, score_mode
from app.analysis.text import find_terms, normalize_text


class NoLabelDataError(ValueError):
    """Neither a nutrition table nor an ingredient list could be found."""


MODE_ALIASES = {
    "weight loss": "weight_loss",
    "weightloss": "weight_loss",
    "fat_loss": "weight_loss",
    "diabetic": "diabetes",
    "blood_sugar": "diabetes",
}


def normalize_mode(mode: str | None) -> Mode:
    m = (mode or "general").strip().lower()
    m = MODE_ALIASES.get(m, m)
    return m if m in MODES else "general"  # type: ignore[return-value]


def analyze_label(
    text: str,
    *,
    mode: str = "general",
    profile: AnalysisProfile | None = None,
    source: str = "text",
) -> AnalysisReport:
    primary = normalize_mode(mode)
    clean = normalize_text(text)

    ingredients, span = parse_ingredients(clean)
    parsed = parse_nutrition(clean, exclude=span)
    if not parsed.found_any and not ingredients.items:
        raise NoLabelDataError(
            "We couldn't find a nutrition table or an ingredient list. "
            "Try a sharper, well-lit photo of the back of the pack, or paste the label text."
        )
    facts = parsed.facts
    warnings = list(parsed.warnings)

    additives, additive_bases = detect.detect_additives(ingredients)
    allergens = detect.detect_allergens(ingredients, clean, additive_bases, profile)
    added_sugars = detect.detect_added_sugars(ingredients)
    processing = detect.estimate_processing(ingredients, additives)
    diet = detect.classify_diet(ingredients, additive_bases, profile)

    nutri = None
    if parsed.found_any:
        nutri = compute_nutri_score(
            facts.per_100g, beverage=facts.is_liquid, fruit_veg_pct=detect.fruit_veg_percent(ingredients)
        )

    top = [i.name for i in ingredients.items[:3]]
    flat = flatten(ingredients.items)
    inp = ScoringInput(
        n=facts.per_100g,
        is_liquid=facts.is_liquid,
        has_nutrition=parsed.found_any,
        has_ingredients=bool(ingredients.items),
        first_ingredients=top,
        added_sugars=added_sugars,
        first_is_sugar=bool(top) and detect.is_sugar(top[0]),
        second_is_sugar=len(top) > 1 and detect.is_sugar(top[1]),
        first_grain=detect.grain_type(top[0]) if top else None,
        high_gi_carbs=sorted(set(find_terms(" , ".join(flat), list(kb.HIGH_GI_CARBS)))),
        trans_sources=detect.detect_trans_fat_sources(ingredients),
        palm_oil=detect.has_palm_oil(ingredients),
        processing=processing,
        additives=additives,
        nutri_score=nutri,
    )
    scores = {m: score_mode(inp, m) for m in MODES}
    confidence = assess_confidence(
        facts, ingredients, mode=primary, source=source, nutrition_found=parsed.found_any, warnings=warnings
    )

    return AnalysisReport(
        mode=primary,
        nutrition=facts,
        ingredients=ingredients,
        allergens=allergens,
        additives=additives,
        added_sugars=added_sugars,
        processing=processing,
        diet=diet,
        nutri_score=nutri,
        scores=scores,
        confidence=confidence,
        warnings=warnings,
    )
