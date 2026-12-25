"""Detectors that turn a parsed ingredient list into allergens, additives, diet and processing facts."""

from __future__ import annotations

import re

from app.analysis.ingredients import flatten
from app.analysis.knowledge import ingredients_kb as kb
from app.analysis.knowledge.additives import (
    ADDITIVES,
    CLASS_WORDS,
    NAME_TO_CODE,
    category_for_code,
)
from app.analysis.knowledge.allergens import ALLERGENS, SULPHITE_CODES, AllergenDef
from app.analysis.models import (
    Additive,
    AllergenHit,
    AllergenInfo,
    AnalysisProfile,
    DietInfo,
    Ingredient,
    IngredientsInfo,
    ProcessingInfo,
)
from app.analysis.text import contains_term, find_terms, nice_case

_ROMAN = {"i": "i", "ii": "ii", "iii": "iii", "iv": "iv", "v": "v", "vi": "vi"}
_PREFIXED_CODE_RE = re.compile(
    r"(?<![a-z0-9])(?:e|ins|inr)\s*-?\s*(\d{3,4})\s*(?:[\(\[]\s*([ivx]{1,4})\s*[\)\]]|([a-f])(?![a-z])|\s([ivx]{1,4})(?![a-z]))?",
    re.IGNORECASE,
)
_BARE_CODE_RE = re.compile(
    r"(?<![\d.])(\d{3,4})\s*(?:[\(\[]\s*([ivx]{1,4})\s*[\)\]]|([a-f])(?![a-z])|\s([ivx]{1,4})(?![a-z]))?(?![\d%])",
    re.IGNORECASE,
)


# --- Allergens --------------------------------------------------------------------------------


def _match_allergen(text: str, allergen: AllergenDef) -> list[str]:
    cleaned = text
    for phrase in allergen.exclusions:
        cleaned = re.sub(rf"(?<![a-z]){re.escape(phrase)}(?![a-z])", " ", cleaned, flags=re.IGNORECASE)
    return find_terms(cleaned, list(allergen.terms))


_MAY_CONTAIN_RE = re.compile(
    r"(?:may\s+(?:also\s+)?contain|traces?\s+of|(?:produced|processed|manufactured|made|packed)\s+(?:in|on)\s+"
    r"(?:a\s+)?(?:factory|facility|plant|premises|line|equipment)[^.\n]*?(?:handles?|processes|also|uses)|"
    r"shared\s+equipment)[^.\n]*",
    re.IGNORECASE,
)
_CONTAINS_RE = re.compile(
    r"(?:allergen(?:s|\s+information|\s+advice)?\s*[:\-]\s*(?:contains?\s*)?|(?<![a-z])contains?\s*[:\-]?\s+)([^.\n]*)",
    re.IGNORECASE,
)


def detect_allergens(
    info: IngredientsInfo, full_text: str, codes: set[str], profile: AnalysisProfile | None
) -> AllergenInfo:
    terms_text = " , ".join(flatten(info.items))
    may_text = " , ".join(m.group(0) for m in _MAY_CONTAIN_RE.finditer(full_text))
    # Declarations ("Contains: wheat, milk") outside the may-contain sentences.
    decl_source = _MAY_CONTAIN_RE.sub(" ", full_text)
    declared = " , ".join(m.group(1) for m in _CONTAINS_RE.finditer(decl_source))

    contains: list[AllergenHit] = []
    may: list[AllergenHit] = []
    for allergen in ALLERGENS:
        hits = _match_allergen(terms_text + " , " + declared, allergen)
        if allergen.code == "sulphites" and codes & SULPHITE_CODES:
            hits.append("E22x sulphite code")
        if hits:
            contains.append(AllergenHit(code=allergen.code, label=allergen.label, matches=sorted(set(hits))))
            continue
        may_hits = _match_allergen(may_text, allergen)
        if may_hits:
            may.append(AllergenHit(code=allergen.code, label=allergen.label, matches=sorted(set(may_hits))))

    alerts: list[str] = []
    if profile and profile.allergens:
        wanted = set(profile.allergens)
        alerts = [h.code for h in contains + may if h.code in wanted]
    return AllergenInfo(contains=contains, may_contain=may, alerts=sorted(set(alerts)))


# --- Additives --------------------------------------------------------------------------------


def _normalise_code(base: str, suffix: str | None) -> str:
    suffix = (suffix or "").lower()
    if suffix in _ROMAN:
        return f"{base}{_ROMAN[suffix]}"
    return f"{base}{suffix}"


def _codes_in(text: str, allow_bare: bool) -> list[str]:
    found: list[str] = []
    for m in _PREFIXED_CODE_RE.finditer(text):
        found.append(_normalise_code(m.group(1), m.group(2) or m.group(3) or m.group(4)))
    if allow_bare:
        stripped = _PREFIXED_CODE_RE.sub(" ", text)
        for m in _BARE_CODE_RE.finditer(stripped):
            base = int(m.group(1))
            if 100 <= base <= 1599:
                found.append(_normalise_code(m.group(1), m.group(2) or m.group(3) or m.group(4)))
    return found


def _lookup(code: str) -> tuple[str, Additive]:
    base = re.match(r"\d+", code).group(0)  # type: ignore[union-attr]
    entry = ADDITIVES.get(code) or ADDITIVES.get(base)
    display = "E" + code
    if entry:
        return code, Additive(
            code=display, name=entry.name, category=entry.category, concern=entry.concern, note=entry.note
        )  # type: ignore[arg-type]
    return code, Additive(code=display, name=f"Additive {display}", category=category_for_code(int(base)))


def _walk(items: list[Ingredient], parent_has_class: bool = False):  # type: ignore[no-untyped-def]
    for item in items:
        low = item.name.lower()
        has_class = parent_has_class or any(contains_term(low, w) for w in CLASS_WORDS)
        yield item, has_class
        yield from _walk(item.children, has_class)


def detect_additives(info: IngredientsInfo) -> tuple[list[Additive], set[str]]:
    by_code: dict[str, Additive] = {}
    named: list[Additive] = []
    for item, has_class in _walk(info.items):
        low = item.name.lower()
        is_code_token = re.fullmatch(r"(?:e|ins|inr)?\s*\d{3,4}.*", low) is not None and len(low) <= 12
        for code in _codes_in(low, allow_bare=has_class or is_code_token):
            key, additive = _lookup(code)
            by_code.setdefault(key, additive)
    # Named additives ("sodium benzoate") without a code.
    text = " , ".join(flatten(info.items))
    seen_bases = {re.match(r"\d+", c).group(0) for c in by_code}  # type: ignore[union-attr]
    for name, code in sorted(NAME_TO_CODE.items(), key=lambda kv: -len(kv[0])):
        base = re.match(r"\d+", code).group(0)  # type: ignore[union-attr]
        if base in seen_bases or code in by_code:
            continue
        if contains_term(text, name):
            key, additive = _lookup(code)
            by_code[key] = additive
            seen_bases.add(base)
    for additive in by_code.values():
        named.append(additive)
    order = {"high": 0, "moderate": 1, "low": 2, "none": 3}
    named.sort(key=lambda a: (order[a.concern], a.code or ""))
    return named, {re.match(r"\d+", c).group(0) for c in by_code}  # type: ignore[union-attr]


# --- Sugars, flours, processing ----------------------------------------------------------------


def _strip(text: str, phrases: tuple[str, ...]) -> str:
    for p in phrases:
        text = re.sub(rf"(?<![a-z]){re.escape(p)}(?![a-z])", " ", text, flags=re.IGNORECASE)
    return text


def detect_added_sugars(info: IngredientsInfo) -> list[str]:
    found: set[str] = set()
    for name in flatten(info.items):
        cleaned = _strip(name, kb.NOT_ADDED_SUGAR)
        hits = find_terms(cleaned, list(kb.ADDED_SUGARS))
        # Prefer the most specific phrase ("invert sugar syrup" over "sugar").
        hits = [h for h in hits if not any(h != o and h in o for o in hits)]
        found.update(hits)
    return sorted(found)


def is_sugar(name: str) -> bool:
    cleaned = _strip(name.lower(), kb.NOT_ADDED_SUGAR)
    return bool(find_terms(cleaned, list(kb.ADDED_SUGARS)))


def grain_type(name: str) -> str | None:
    low = name.lower()
    if find_terms(low, list(kb.WHOLE_GRAINS)) and not contains_term(low, "refined"):
        return "whole"
    if find_terms(low, list(kb.REFINED_FLOURS)):
        return "refined"
    return None


def estimate_processing(info: IngredientsInfo, additives: list[Additive]) -> ProcessingInfo:
    if not info.items:
        return ProcessingInfo()
    text = " , ".join(flatten(info.items))
    markers: set[str] = set()
    for marker, terms in kb.UPF_MARKERS.items():
        cleaned = _strip(text, ("flavour enhancer", "flavor enhancer")) if marker == "flavourings" else text
        if find_terms(cleaned, list(terms)):
            markers.add(marker)
    for a in additives:
        mapped = kb.UPF_ADDITIVE_CATEGORIES.get(a.category)
        if mapped:
            markers.add(mapped)
    if markers:
        return ProcessingInfo(level=4, label="Ultra-processed", markers=sorted(markers))
    culinary = bool(find_terms(text, list(kb.CULINARY_INGREDIENTS)))
    if info.count == 1:
        if culinary:
            return ProcessingInfo(level=2, label="Processed culinary ingredient")
        return ProcessingInfo(level=1, label="Unprocessed or minimally processed")
    if culinary or additives:
        return ProcessingInfo(level=3, label="Processed")
    return ProcessingInfo(level=1, label="Unprocessed or minimally processed")


def detect_trans_fat_sources(info: IngredientsInfo) -> list[str]:
    text = " , ".join(flatten(info.items))
    text = _strip(text, ("fully hydrogenated",))
    hits = find_terms(text, list(kb.TRANS_FAT_SOURCES))
    return [h for h in hits if not any(h != o and h in o for o in hits)]


def has_palm_oil(info: IngredientsInfo) -> bool:
    return bool(find_terms(" , ".join(flatten(info.items)), list(kb.PALM_OIL)))


# --- Diet ---------------------------------------------------------------------------------------


def classify_diet(info: IngredientsInfo, additive_bases: set[str], profile: AnalysisProfile | None) -> DietInfo:
    if not info.items:
        return DietInfo()
    text = " , ".join(flatten(info.items))
    meat_text = _strip(text, kb.NOT_MEAT + kb.ANIMAL_EXCLUSIONS)
    meat = sorted(set(find_terms(meat_text, list(kb.MEAT_FISH))))
    if additive_bases & kb.NON_VEG_CODES - {"904"}:
        meat += [f"E{c}" for c in sorted(additive_bases & (kb.NON_VEG_CODES - {"904"}))]
    animal_text = _strip(text, kb.ANIMAL_EXCLUSIONS)
    animal = sorted(set(find_terms(animal_text, list(kb.OTHER_ANIMAL))))
    animal += [f"E{c}" for c in sorted(additive_bases & kb.NON_VEGAN_CODES) if f"E{c}" not in meat]
    egg = bool(find_terms(animal_text, list(kb.EGG_TERMS)))
    vegetarian = not meat
    vegan = vegetarian and not animal
    diet = DietInfo(
        vegetarian=vegetarian,
        vegan=vegan,
        contains_egg=egg,
        non_vegetarian_sources=[nice_case(m) for m in meat],
        animal_sources=[nice_case(a) for a in animal],
    )
    pref = profile.diet if profile else "none"
    if pref == "vegan" and not vegan:
        diet.alert = "Not vegan: contains " + ", ".join((meat + animal)[:4]) + "."
    elif pref in ("vegetarian", "eggless_vegetarian") and not vegetarian:
        diet.alert = "Not vegetarian: contains " + ", ".join(meat[:4]) + "."
    elif pref == "eggless_vegetarian" and egg:
        diet.alert = "Contains egg."
    return diet


def fruit_veg_percent(info: IngredientsInfo) -> float:
    total = 0.0
    for item in info.items:
        low = item.name.lower()
        if (
            item.percent
            and find_terms(low, list(kb.FRUIT_VEG_NUTS))
            and not re.search(r"syrup|starch|oil|flavou?r|extract|concentrate|powder|sugar", low)
        ):
            total += item.percent
    return min(total, 100.0)


def ingredient_display(item: Ingredient) -> str:
    return nice_case(item.name)
