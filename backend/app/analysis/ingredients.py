"""Ingredient-list extraction with nested sub-ingredients and percentages."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.analysis.models import Ingredient, IngredientsInfo
from app.analysis.text import nice_case

_START_RE = re.compile(r"(?<![a-z])ingredi?ents?\s*(?:list)?\s*[:;\-.]?\s*", re.IGNORECASE)
_END_RE = re.compile(
    r"\.\s*(?:contains?|allergen\w*)\b|\n\s*contains?\b|"
    r"(?<![a-z])(?:"
    r"contains?\s*[:\-]|allergen|may\s+contain|may\s+also\s+contain|traces?\s+of|"
    r"nutrition(?:al)?\s+(?:facts|information|info|value)|typical\s+values|"
    r"manufactured|mfd\.?|mfg\.?|marketed|packed\s+(?:by|in|on)|best\s+before|use\s+by|expiry|"
    r"store\s+in|storage|net\s+(?:wt|weight|qty|quantity|content)|serving\s+size|directions|"
    r"for\s+allergens|produced\s+in|made\s+in\s+a|customer\s+care|fssai|lic\.?\s*no|batch\s+no|"
    r"amount\s+per|energy\s+\d|calories\s+\d"
    r")",
    re.IGNORECASE,
)
_PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
# A bare additive code such as "503(ii)", "INS 500 ii", "E150d" or "322".
_CODE_TOKEN_RE = re.compile(
    r"(?:e|ins|inr)?\s*-?\s*\d{3,4}\s*(?:[\(\[]\s*[ivx]{1,4}\s*[\)\]]|[a-f]|[ivx]{1,4})?", re.IGNORECASE
)
_OPEN, _CLOSE = "([{", ")]}"


@dataclass
class IngredientSection:
    text: str
    span: tuple[int, int]


def find_ingredient_section(text: str) -> IngredientSection | None:
    m = _START_RE.search(text)
    if not m:
        return None
    start = m.end()
    tail = text[start:]
    end_m = _END_RE.search(tail)
    stop = end_m.start() if end_m else len(tail)
    blank = tail.find("\n\n")
    if blank != -1:
        stop = min(stop, blank)
    body = tail[:stop]
    # Ingredient lists usually end with a full stop that isn't inside a number.
    dot = re.search(r"\.(?=\s*(?:\n|$))", body)
    if dot and dot.start() > 10:
        body = body[: dot.start()]
    span = (m.start(), start + len(body))
    body = re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", body, flags=re.IGNORECASE)  # hyphenated wraps
    body = re.sub(r"\s*\n\s*", " ", body).strip(" .,;:")
    return IngredientSection(text=body, span=span) if body else None


def _split_top_level(text: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    buf: list[str] = []
    for ch in text:
        if ch in _OPEN:
            depth += 1
        elif ch in _CLOSE:
            depth = max(0, depth - 1)
        if ch in ",;" and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return [p.strip(" .:") for p in parts if p.strip(" .:")]


def _first_group(text: str) -> tuple[str, str]:
    """Split "Name (inner) rest" into ("Name rest", "inner") for the first bracket group."""
    start = next((i for i, c in enumerate(text) if c in _OPEN), -1)
    if start == -1:
        return text, ""
    depth = 0
    for i in range(start, len(text)):
        if text[i] in _OPEN:
            depth += 1
        elif text[i] in _CLOSE:
            depth -= 1
            if depth == 0:
                return (text[:start] + " " + text[i + 1 :]).strip(), text[start + 1 : i]
    return text[:start].strip(), text[start + 1 :]


def _parse_item(token: str, depth: int = 0) -> Ingredient | None:
    token = re.sub(r"\s+", " ", token).strip(" .:-*")
    token = re.sub(r"^(?:and|&)\s+", "", token, flags=re.IGNORECASE)
    if not token:
        return None
    if _CODE_TOKEN_RE.fullmatch(token):
        compact = re.sub(r"\s+", "", token).lower()
        return Ingredient(name=re.sub(r"^(e|ins|inr)-?", lambda m: m.group(1).upper() + " ", compact).strip())
    name, inner = _first_group(token)
    percent: float | None = None
    children: list[Ingredient] = []

    pm = _PERCENT_RE.search(name)
    if pm:
        percent = float(pm.group(1))
        name = _PERCENT_RE.sub("", name)
    inner = inner.strip()
    if inner:
        inner_pct = _PERCENT_RE.fullmatch(inner.strip())
        if inner_pct and percent is None:
            percent = float(inner_pct.group(1))
        elif depth < 3:
            for part in _split_top_level(inner):
                child = _parse_item(part, depth + 1)
                if child:
                    children.append(child)
    name = re.sub(r"\s+", " ", name).strip(" .:-*")
    if not name and children:
        name, children = children[0].name, children[1:]
    if not name:
        return None
    if percent is not None and not 0 < percent <= 100:
        percent = None
    return Ingredient(name=nice_case(name), percent=percent, children=children)


def parse_ingredients(text: str) -> tuple[IngredientsInfo, tuple[int, int] | None]:
    section = find_ingredient_section(text)
    if not section:
        return IngredientsInfo(), None
    items = [i for i in (_parse_item(t) for t in _split_top_level(section.text)) if i]
    # Drop OCR junk: very short fragments that are not additive codes.
    items = [i for i in items if len(i.name) > 1 or i.children]
    return IngredientsInfo(items=items, count=len(items), text=section.text), section.span


def flatten(items: list[Ingredient]) -> list[str]:
    """Every ingredient and sub-ingredient as "name (children...)" strings, lowercase."""
    out: list[str] = []
    for item in items:
        if item.children:
            out.append(f"{item.name} ({', '.join(flatten(item.children))})".lower())
        else:
            out.append(item.name.lower())
        out.extend(flatten(item.children))
    return out
