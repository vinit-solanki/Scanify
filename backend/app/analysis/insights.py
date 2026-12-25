"""Deterministic, plain-language explanation of a report. Always available, never invents data."""

from __future__ import annotations

from app.analysis.models import AnalysisReport, Explanation, Mode
from app.analysis.scoring import mode_label

_TSP_SUGAR_G = 4.0


def _per_serving_sugar(report: AnalysisReport) -> str | None:
    s = report.nutrition.per_serving
    size = report.nutrition.serving_size_g
    if s and s.sugars_g and size and s.sugars_g >= 2:
        tsp = s.sugars_g / _TSP_SUGAR_G
        unit = "ml" if report.nutrition.is_liquid else "g"
        return f"One serving ({size:.0f} {unit}) has {s.sugars_g:.1f} g of sugar, about {tsp:.1f} teaspoons."
    return None


_MODE_TIPS: dict[Mode, dict[str, str]] = {
    "general": {
        "sugars": "Look for a similar product with under 5 g of sugar per 100 g.",
        "sodium": "Balance it with low-salt meals the rest of the day.",
        "saturated_fat": "Choose versions made with unsaturated oils rather than palm oil or vanaspati.",
        "ultra_processed": "Keep ultra-processed foods as occasional treats rather than daily staples.",
        "energy": "Pre-portion it instead of eating from the pack.",
        "default": "Compare labels per 100 g; it's the fairest way to compare products.",
    },
    "diabetes": {
        "sugars": "Pair it with protein or fibre (nuts, curd, salad) to soften the blood-sugar spike.",
        "net_carbs": "Count it as a carbohydrate portion and adjust the rest of the meal.",
        "sugar_first": "Products with sugar as the first ingredient are best avoided.",
        "refined_first": "Swap refined-flour products for whole-grain or millet-based versions.",
        "high_gi": "Ingredients like maltodextrin and glucose syrup act like sugar; check your glucose response.",
        "default": "Check your post-meal glucose the first few times you eat this.",
    },
    "weight_loss": {
        "energy": "Measure a portion first; calorie-dense foods add up quickly.",
        "fat": "Pick lower-fat versions or smaller portions.",
        "sugars": "Sugary foods digest fast and leave you hungry sooner; save them for occasional treats.",
        "ultra_processed": "Ultra-processed snacks are easy to overeat; choose whole-food snacks instead.",
        "protein_share": "Good protein density helps keep you full; this is a helpful choice.",
        "default": "Prioritise foods with more protein and fibre per calorie.",
    },
}


def build_rule_explanation(report: AnalysisReport, mode: Mode | None = None) -> Explanation:
    mode = mode or report.mode
    result = report.scores[mode]
    negatives = [f for f in result.factors if f.impact < 0]
    # Small bonuses ("some fibre" in a biscuit) are real but not worth praising in prose.
    positives = [f for f in result.factors if f.impact >= 2.5]

    lead = f"{result.verdict}: {result.value}/100 ({result.category}) for {mode_label(mode).lower()}."
    reasons = []
    if negatives:
        reasons.append("The main concerns are " + _join([f.label.lower() for f in negatives[:2]]))
    if positives:
        reasons.append(
            ("on the plus side, " if negatives else "It scores well thanks to ")
            + _join([f.label.lower() for f in positives[:2]])
        )
    summary = lead + (" " + "; ".join(reasons) + "." if reasons else "")
    if report.confidence.level == "low":
        summary += " Some label data was missing or unclear, so treat this as an estimate."

    pos_lines = [f"{f.label}: {f.detail}" for f in positives[:4]]
    if report.diet.vegan:
        pos_lines.append("Suitable for vegans based on the ingredient list.")
    elif report.diet.vegetarian:
        pos_lines.append("Vegetarian based on the ingredient list.")
    if report.ingredients.items and not report.additives:
        pos_lines.append("No additives detected.")

    con_lines = [f"{f.label}: {f.detail}" for f in negatives[:5]]
    if report.allergens.alerts:
        labels = [
            h.label
            for h in report.allergens.contains + report.allergens.may_contain
            if h.code in report.allergens.alerts
        ]
        con_lines.insert(0, f"Contains allergens you avoid: {', '.join(labels)}.")
    if report.diet.alert:
        con_lines.insert(0, report.diet.alert)

    tips: list[str] = []
    serving_tip = _per_serving_sugar(report)
    if serving_tip:
        tips.append(serving_tip)
    table = _MODE_TIPS[mode]
    for f in negatives + positives:
        tip = table.get(f.code)
        if tip and tip not in tips:
            tips.append(tip)
        if len(tips) >= 3:
            break
    if len(tips) < 3:
        tips.append(table["default"])

    return Explanation(
        status="ready",
        source="rules",
        summary=summary,
        positives=pos_lines[:4],
        concerns=con_lines[:5],
        tips=tips[:3],
    )


def _join(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]
