"""Nutrition-table parser.

Handles the layouts seen on real packs:

* Indian / EU labels with several columns: ``Per 100g | Per serve (30g) | %RDA``
* US "Nutrition Facts" panels that are per serving with %DV columns
* Energy given in kJ, kcal or both (``2000kJ / 478kcal``)
* Salt instead of sodium, ``<0.5 g``, ``Nil``/``Trace``, ``of which sugars``
* Several nutrients on one OCR line (``Total Fat 8g Saturated Fat 1g``)

Values are normalised to canonical units (g, mg for cholesterol/sodium, kcal) and to a
per-100 g (or ml) basis. A physical-plausibility check catches per-100 g columns that
were mistaken for per-serving ones, and the other way round.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.analysis.models import Nutrients, NutritionFacts

# Order matters only for aliases that can start at the same position.
_ALIASES: list[tuple[str, str]] = [
    ("ignore", r"calories\s+from\s+fat|energy\s+from\s+fat|(?:calories|kcal)\s+per\s+gram"),
    ("ignore", r"(?:mono|poly)\s*-?\s*unsaturat\w*(?:\s+fat(?:ty\s+acids)?)?|unsaturat\w*(?:\s+fat(?:ty\s+acids)?)?"),
    (
        "ignore",
        r"sugar\s+alcohols?|polyols|starch|vitamin\s*[a-z]?\d*|calcium|iron|potassium|magnesium|zinc"
        r"|phosphorus|iodine|folic\s+acid|omega\s*-?\s*\d+|servings?\s+per\s+\w+",
    ),
    ("saturated_fat_g", r"saturated\s+fat(?:ty\s+acids)?|saturates|saturated|sat\.?\s*fat"),
    ("trans_fat_g", r"trans\s*-?\s*fat(?:ty\s+acids)?|trans"),
    ("fat_g", r"total\s+fat|total\s+lipids?|fats?|lipids?"),
    ("energy_kcal", r"energy|calories|calorie"),
    ("cholesterol_mg", r"cholesterol"),
    ("sodium_mg", r"sodium"),
    ("salt_g", r"salt(?:\s+equivalent)?"),
    ("added_sugars_g", r"added\s+sugars?"),
    ("sugars_g", r"total\s+sugars?|sugars?"),
    ("fiber_g", r"(?:total\s+)?dietary\s+fib(?:er|re)s?|fib(?:er|re)s?"),
    ("carbohydrate_g", r"total\s+carbohydrates?|carbohydrates?|total\s+carbs?|carbs?"),
    ("protein_g", r"proteins?"),
]
_FIELD_BY_GROUP = {f"a{i}": name for i, (name, _) in enumerate(_ALIASES)}
_ALIAS_RE = re.compile(
    r"(?<![a-z])(?:" + "|".join(f"(?P<a{i}>{pat})" for i, (_, pat) in enumerate(_ALIASES)) + r")(?![a-z])",
    re.IGNORECASE,
)

_VALUE_RE = re.compile(
    r"(?P<lt><|less\s+than\s*)?(?P<num>\d+(?:\.\d+)?)\s*(?P<unit>kcal|kj|cal|mcg|mg|g|ml|%)?(?![a-z])",
    re.IGNORECASE,
)
_NIL_RE = re.compile(r"(?<![a-z])(?:nil|trace|traces|none)(?![a-z])", re.IGNORECASE)
_PER_QTY_RE = re.compile(r"per\s+\d+(?:\.\d+)?\s*(?:g|ml)\b|/\s*100\s*(?:g|ml)\b", re.IGNORECASE)
_UNIT_HINT_RE = re.compile(r"[\(\[]\s*(kcal|kj|mg|mcg|g)\s*[\)\]]|\bin\s+(kcal|kj|mg|g)\b", re.IGNORECASE)

_FOOTNOTE_RE = re.compile(
    r"percent\s+daily\s+values?|daily\s+values?\s+are\s+based|calories\s+per\s+gram|%\s*daily\s+value\s*\*?\s*tells"
    r"|\*\s*(?:approx|percent)",
    re.IGNORECASE,
)

_PER_100_RE = re.compile(r"(?:per|/)\s*100\s*(g|ml)\b", re.IGNORECASE)
_PER_SERVING_RE = re.compile(
    r"amount\s+per\s+serving|per\s+(?:serv(?:e|ing)s?|portion|pack(?:et)?|piece|biscuit|bar|cup|slice|unit|sachet|pouch)"
    r"|per\s+(?!100\s*(?:g|ml)\b)\d+(?:\.\d+)?\s*(?:g|ml)\b",
    re.IGNORECASE,
)
_SERVING_SIZE_RE = re.compile(r"serving\s*size\s*[:\-]?\s*(?P<text>[^\n]{1,70})", re.IGNORECASE)
_HEADER_QTY_RE = re.compile(
    r"per\s+(?:serv(?:e|ing)|portion|pack(?:et)?|piece|biscuit|bar|sachet|pouch)\s*(?:of\s*)?[\(\[]?\s*"
    r"(?P<q>\d+(?:\.\d+)?)\s*(?P<u>g|ml)\b"
    r"|per\s+(?!100\s*(?:g|ml)\b)(?P<q2>\d+(?:\.\d+)?)\s*(?P<u2>g|ml)\b",
    re.IGNORECASE,
)
_QTY_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(g|ml|grams?|millilit(?:er|re)s?)\b", re.IGNORECASE)
_KJ_RE = re.compile(r"kj", re.IGNORECASE)
_KCAL_RE = re.compile(r"k?cal", re.IGNORECASE)
_SERVINGS_PER_RE = re.compile(r"servings?\s+per\s+\w+|no\.?\s+of\s+servings?", re.IGNORECASE)
_OZ_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:oz|ounces?)\b", re.IGNORECASE)

_PERCENT_RE = re.compile(r"(?<![\d.])(\d{1,3})\s*%")
_EXPLICIT_UNIT_RE = re.compile(r"\d\s?(?:mg|g)\b", re.IGNORECASE)
_LONE_NUMBER_RE = re.compile(r"^\s*(\d{2,3})\s*$")

# Daily reference values used only to sanity-check OCR'd %DV columns
# (US 2016+, US pre-2016 and EU reference intakes).
_DAILY_VALUES: dict[str, tuple[float, ...]] = {
    "fat_g": (78, 65, 70),
    "saturated_fat_g": (20,),
    "carbohydrate_g": (275, 300, 260),
    "fiber_g": (28, 25),
    "protein_g": (50,),
    "added_sugars_g": (50,),
    "sugars_g": (90,),
}

_DEFAULT_UNIT = {
    "energy_kcal": "kcal",
    "cholesterol_mg": "mg",
    "sodium_mg": "mg",
    "salt_g": "g",
}
MACRO_FIELDS = ("fat_g", "carbohydrate_g", "protein_g")


@dataclass
class _Value:
    amount: float
    unit: str


@dataclass
class ParseResult:
    facts: NutritionFacts
    warnings: list[str] = field(default_factory=list)
    found_any: bool = False


def _to_canonical(fieldname: str, amount: float, unit: str) -> float | None:
    unit = unit.lower()
    if fieldname == "energy_kcal":
        return amount / 4.184 if unit == "kj" else amount
    if fieldname in ("sodium_mg", "cholesterol_mg"):
        return {"g": amount * 1000, "mcg": amount / 1000}.get(unit, amount)
    # grams
    return {"mg": amount / 1000, "mcg": amount / 1_000_000}.get(unit, amount)


def _repair_g_misread(fieldname: str, num: str, segment: str, explicit_units: bool) -> float | None:
    """OCR often reads the unit "g" as a "9": "Total Fat 7g" becomes "Total Fat 79".

    Returns the repaired amount, or ``None`` to keep the value as read. A %DV figure on the
    same row decides when there is one; otherwise a unitless number ending in 9 on a label
    that otherwise prints units is treated as a misread.
    """
    if fieldname in _DEFAULT_UNIT or "." in num or len(num) < 2 or not num.endswith("9"):
        return None
    original, repaired = float(num), float(num[:-1])
    pct = _PERCENT_RE.search(segment)
    dvs = _DAILY_VALUES.get(fieldname)
    if pct and dvs:
        stated = float(pct.group(1))

        def error(v: float) -> float:
            return min(abs(v / dv * 100 - stated) for dv in dvs)

        return repaired if error(repaired) < error(original) else None
    return repaired if explicit_units else None


def _extract_values(fieldname: str, label: str, text: str, explicit_units: bool = False) -> list[float]:
    hint_m = _UNIT_HINT_RE.search(label + " " + text[:12])
    hint = next((g for g in hint_m.groups() if g), None).lower() if hint_m else None
    cleaned = _PER_QTY_RE.sub(" ", text)
    raw: list[_Value] = []
    for m in _VALUE_RE.finditer(cleaned):
        unit = (m.group("unit") or "").lower()
        if unit == "%":
            continue
        amount = float(m.group("num"))
        if not unit and not hint:
            repaired = _repair_g_misread(fieldname, m.group("num"), cleaned[m.end() :], explicit_units)
            if repaired is not None:
                amount, unit = repaired, "g"
        if m.group("lt"):
            amount = amount / 2  # "<0.5 g" -> best estimate is half the bound
        if not unit:
            unit = hint or _DEFAULT_UNIT.get(fieldname, "g")
            if fieldname == "sodium_mg" and not hint and amount < 5 and "." in m.group("num"):
                unit = "g"  # "Sodium 0.35" is grams
        raw.append(_Value(amount, unit))
    if not raw and _NIL_RE.search(text):
        return [0.0]

    if fieldname == "energy_kcal":
        kcal = [v.amount for v in raw if v.unit in ("kcal", "cal")]
        if kcal:
            return kcal
        kj = [v for v in raw if v.unit == "kj"]
        if kj:
            return [v.amount / 4.184 for v in kj]
        return [v.amount for v in raw if v.unit not in ("g", "mg", "mcg", "ml")]

    out: list[float] = []
    for v in raw:
        if v.unit in ("kcal", "kj", "cal", "ml"):
            continue
        converted = _to_canonical(fieldname, v.amount, v.unit)
        if converted is not None:
            out.append(converted)
    return out


def _detect_columns(lines: list[str]) -> tuple[list[str], bool]:
    """Return the column order (e.g. ["100g", "serving"]) and whether values are per ml."""
    hits: list[tuple[int, int, str]] = []
    is_liquid = False
    for li, line in enumerate(lines):
        line = _SERVINGS_PER_RE.sub(" ", line)
        for m in _PER_100_RE.finditer(line):
            hits.append((li, m.start(), "100g"))
            is_liquid = is_liquid or m.group(1).lower() == "ml"
        for m in _PER_SERVING_RE.finditer(line):
            hits.append((li, m.start(), "serving"))
    if not hits:
        return [], is_liquid
    hits.sort()
    # Columns are read from the header line: the first line that names a basis.
    header_line = hits[0][0]
    order: list[str] = []
    for li, _, kind in hits:
        if li == header_line and kind not in order:
            order.append(kind)
    for _, _, kind in hits:
        if kind not in order:
            order.append(kind)
    return order, is_liquid


def _parse_serving_size(text: str) -> tuple[float | None, str | None, bool]:
    m = _SERVING_SIZE_RE.search(text)
    if m:
        desc = m.group("text").strip(" :-")
        qty = list(_QTY_RE.finditer(desc))
        if qty:
            last = qty[-1]
            return float(last.group(1)), desc, last.group(2).lower().startswith("m")
        oz = _OZ_RE.search(desc)
        if oz:
            return round(float(oz.group(1)) * 28.35, 1), desc, False
    h = _HEADER_QTY_RE.search(text)
    if h:
        q = h.group("q") or h.group("q2")
        u = (h.group("u") or h.group("u2")).lower()
        return float(q), f"{q} {u}", u == "ml"
    return None, (m.group("text").strip() if m else None), False


def _scale(n: Nutrients, factor: float) -> Nutrients:
    return Nutrients(**{k: (round(v * factor, 3) if v is not None else None) for k, v in n.model_dump().items()})


def _fill_salt_sodium(n: Nutrients) -> None:
    if n.sodium_mg is None and n.salt_g is not None:
        n.sodium_mg = round(n.salt_g * 400, 1)
    elif n.salt_g is None and n.sodium_mg is not None:
        n.salt_g = round(n.sodium_mg / 400, 3)


def _implausible(n: Nutrients) -> bool:
    macros = sum(getattr(n, f) or 0 for f in MACRO_FIELDS)
    return macros > 105 or (n.energy_kcal or 0) > 950 or (n.sodium_mg or 0) > 40_000


# Physical maxima per 100 g; anything above is an OCR misread, not food.
_MAX_PER_100: dict[str, float] = {
    "energy_kcal": 950,
    "fat_g": 100,
    "saturated_fat_g": 100,
    "trans_fat_g": 100,
    "carbohydrate_g": 100,
    "sugars_g": 100,
    "added_sugars_g": 100,
    "fiber_g": 100,
    "protein_g": 100,
    "salt_g": 100,
    "sodium_mg": 40_000,
    "cholesterol_mg": 5_000,
}


def _drop_impossible(per_100: Nutrients, per_serving: Nutrients | None) -> list[str]:
    dropped = []
    for name, limit in _MAX_PER_100.items():
        value = getattr(per_100, name)
        if value is not None and value > limit:
            setattr(per_100, name, None)
            if per_serving is not None:
                setattr(per_serving, name, None)
            dropped.append(name)
    return dropped


def _energy_fallback(lines: list[str], values: dict[str, list[float]]) -> tuple[float | None, bool]:
    """Recover calories that OCR separated from their label (big "Calories 160" on US panels).

    Returns ``(kcal, estimated)``; ``estimated`` is True when computed from the macros.
    """
    macros = [values.get(f, [None])[0] for f in MACRO_FIELDS]
    estimate = 9 * macros[0] + 4 * macros[1] + 4 * macros[2] if all(m is not None for m in macros) else None
    for line in lines:
        if _FOOTNOTE_RE.search(line):
            break
        m = _LONE_NUMBER_RE.match(line)
        if not m:
            continue
        kcal = float(m.group(1))
        if estimate is None:
            if 10 <= kcal <= 900:
                return kcal, False
        elif estimate > 0 and abs(kcal - estimate) / estimate <= 0.35:
            return kcal, False
    if estimate is not None and estimate > 0:
        return round(estimate), True
    return None, False


def _round(n: Nutrients) -> Nutrients:
    return Nutrients(**{k: (round(v, 2) if v is not None else None) for k, v in n.model_dump().items()})


def parse_nutrition(text: str, exclude: tuple[int, int] | None = None) -> ParseResult:
    """Parse a nutrition table from (normalised) label text.

    ``exclude`` is a character span (the ingredient list) that must not be read as
    nutrition rows, so that "sugar, salt" in an ingredient list is never a nutrient.
    """
    if exclude:
        text = text[: exclude[0]] + "\n" + text[exclude[1] :]
    lines = text.split("\n")
    columns, is_liquid = _detect_columns(lines)
    serving_g, serving_text, serving_liquid = _parse_serving_size(text)
    is_liquid = is_liquid or serving_liquid
    warnings: list[str] = []

    explicit_units = len(_EXPLICIT_UNIT_RE.findall(text)) >= 3
    values: dict[str, list[float]] = {}
    energy_from_kj = False
    for line in lines:
        if _FOOTNOTE_RE.search(line):
            break  # US footnote tables ("Total Fat Less than 65g 80g") are not product values
        matches = list(_ALIAS_RE.finditer(line))
        for i, m in enumerate(matches):
            fieldname = _FIELD_BY_GROUP[m.lastgroup or ""]
            if fieldname == "ignore" or fieldname in values:
                continue
            end = matches[i + 1].start() if i + 1 < len(matches) else len(line)
            found = _extract_values(fieldname, m.group(0), line[m.end() : end], explicit_units)
            if not found and i == 0:
                # "Includes 10g Added Sugars": the number precedes the label.
                found = _extract_values(fieldname, m.group(0), line[: m.start()], explicit_units)
            if found:
                values[fieldname] = found
                if fieldname == "energy_kcal":
                    segment = line[m.end() : end]
                    energy_from_kj = bool(_KJ_RE.search(segment)) and not _KCAL_RE.search(segment)

    facts = NutritionFacts(serving_size_g=serving_g, serving_size_text=serving_text, is_liquid=is_liquid)
    if not values:
        return ParseResult(facts=facts, warnings=warnings, found_any=False)
    if "energy_kcal" not in values and len(values) >= 3:
        kcal, estimated = _energy_fallback(lines, values)
        if kcal is not None:
            values["energy_kcal"] = [kcal]
            if estimated:
                warnings.append("Calories weren't readable, so they were estimated from fat, carbs and protein.")

    if not columns:
        columns = ["serving"] if serving_g else ["unknown"]

    by_column: dict[str, Nutrients] = {}
    for idx, kind in enumerate(columns):
        data = {f: vals[idx] for f, vals in values.items() if idx < len(vals)}
        if data:
            by_column[kind] = Nutrients(**data)
    # A row with fewer values than columns belongs to the first column.
    first = columns[0]
    first_col = by_column.setdefault(first, Nutrients())
    for f, vals in values.items():
        if getattr(first_col, f) is None and vals:
            setattr(first_col, f, vals[0])

    per_100 = by_column.get("100g") or by_column.get("unknown")
    per_serving = by_column.get("serving")

    if per_100 is not None:
        facts.basis = "per_100g"
        if "unknown" in by_column and "100g" not in by_column:
            if _implausible(per_100):
                warnings.append("Some values look too large for 100 g; please double-check the label.")
            else:
                warnings.append("The label didn't say whether values are per 100 g or per serving; assumed per 100 g.")
        if per_serving is None and serving_g:
            per_serving = _scale(per_100, serving_g / 100)
    elif per_serving is not None:
        facts.basis = "per_serving"
        if serving_g and serving_g > 0:
            per_100 = _scale(per_serving, 100 / serving_g)
            if _implausible(per_100) and not _implausible(per_serving):
                per_100 = per_serving
                per_serving = None
                facts.basis = "per_100g"
                warnings.append("Values looked like per-100 g figures, so they were used as such.")
        else:
            per_100 = per_serving
            warnings.append(
                "Values are per serving but the serving size is missing, so they could not be normalised to 100 g."
            )

    assert per_100 is not None
    if _drop_impossible(per_100, per_serving):
        warnings.append("Some values were unreadable or physically impossible, so they were left out.")
    _fill_salt_sodium(per_100)
    facts.per_100g = _round(per_100)
    if per_serving is not None:
        _fill_salt_sodium(per_serving)
        facts.per_serving = _round(per_serving)

    if energy_from_kj:
        warnings.append("Energy was given in kJ and converted to kcal.")
    return ParseResult(facts=facts, warnings=warnings, found_any=True)
