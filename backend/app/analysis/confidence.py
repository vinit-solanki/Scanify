"""How much to trust an analysis: data completeness plus internal consistency checks."""

from __future__ import annotations

from app.analysis.models import Confidence, IngredientsInfo, Mode, NutritionFacts

_FIELD_WEIGHTS: dict[str, float] = {
    "energy_kcal": 0.14,
    "sugars_g": 0.10,
    "saturated_fat_g": 0.07,
    "sodium_mg": 0.07,
    "carbohydrate_g": 0.06,
    "protein_g": 0.05,
    "fat_g": 0.05,
    "fiber_g": 0.04,
}
_FIELD_LABELS = {
    "energy_kcal": "calories",
    "sugars_g": "sugars",
    "saturated_fat_g": "saturated fat",
    "sodium_mg": "sodium/salt",
    "carbohydrate_g": "carbohydrates",
    "protein_g": "protein",
    "fat_g": "total fat",
    "fiber_g": "fibre",
}
# Extra weight on the fields a mode depends on.
_MODE_EXTRA: dict[Mode, dict[str, float]] = {
    "general": {},
    "diabetes": {"carbohydrate_g": 0.06, "sugars_g": 0.05},
    "weight_loss": {"energy_kcal": 0.06, "protein_g": 0.03},
}


def assess_confidence(
    facts: NutritionFacts,
    ingredients: IngredientsInfo,
    *,
    mode: Mode,
    source: str,
    nutrition_found: bool,
    warnings: list[str],
) -> Confidence:
    value = 1.0
    notes: list[str] = []
    missing: list[str] = []
    n = facts.per_100g

    if nutrition_found:
        for fieldname, weight in _FIELD_WEIGHTS.items():
            if getattr(n, fieldname) is None:
                value -= weight + _MODE_EXTRA[mode].get(fieldname, 0)
                missing.append(_FIELD_LABELS[fieldname])
    else:
        value -= 0.45
        missing.append("nutrition table")
        notes.append("No nutrition table was found, so the score relies on ingredients only.")

    if not ingredients.items:
        value -= 0.15
        missing.append("ingredient list")
        notes.append("No ingredient list was found, so additives, allergens and processing could not be checked.")

    if facts.basis == "per_serving" and not facts.serving_size_g:
        value -= 0.2
    if any("assumed per 100 g" in w for w in warnings):
        value -= 0.08
    if source == "image":
        value -= 0.04

    # Consistency checks catch OCR misreads.
    if n.energy_kcal and n.fat_g is not None and n.carbohydrate_g is not None and n.protein_g is not None:
        computed = 9 * n.fat_g + 4 * n.carbohydrate_g + 4 * n.protein_g
        if n.energy_kcal > 40 and abs(computed - n.energy_kcal) / n.energy_kcal > 0.3:
            value -= 0.12
            notes.append(
                f"Calories ({n.energy_kcal:.0f} kcal) don't match fat, carbs and protein (~{computed:.0f} kcal); "
                "a value may have been misread."
            )
    if n.sugars_g is not None and n.carbohydrate_g is not None and n.sugars_g > n.carbohydrate_g + 0.5:
        value -= 0.1
        notes.append("Sugars are higher than total carbohydrates, which suggests a misread value.")
    if n.saturated_fat_g is not None and n.fat_g is not None and n.saturated_fat_g > n.fat_g + 0.5:
        value -= 0.1
        notes.append("Saturated fat is higher than total fat, which suggests a misread value.")
    macros = sum(v or 0 for v in (n.fat_g, n.carbohydrate_g, n.protein_g))
    if macros > 105:
        value -= 0.2
        notes.append("Macronutrients add up to more than 100 g per 100 g; please check the scan.")

    value = round(max(0.05, min(0.99, value)), 2)
    level = "high" if value >= 0.75 else "medium" if value >= 0.5 else "low"
    return Confidence(value=value, level=level, missing=missing, notes=notes)
