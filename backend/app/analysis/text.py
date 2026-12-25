"""Text normalisation and common OCR repairs."""

from __future__ import annotations

import re
import unicodedata

_DASHES = dict.fromkeys(map(ord, "‐‑‒–—―−"), "-")
_QUOTES = {ord("’"): "'", ord("‘"): "'", ord("“"): '"', ord("”"): '"'}

_UNIT = r"(?:g|mg|mcg|kcal|kj|cal|ml|%)"
_RULES: list[tuple[re.Pattern[str], str]] = [
    # Letter O read instead of zero inside or next to numbers: "1Og", "2O0mg", "O.5g".
    (re.compile(r"(?<=\d)[oO](?=\d|\s*" + _UNIT + r"\b)"), "0"),
    (re.compile(r"(?<![\w.])[oO](?=[.,]\d)"), "0"),
    # A lone capital O before a unit: "Cholesterol Omg", "Trans Fat Og", "Vitamin D Omcg".
    (re.compile(r"(?<![\w.])O(?=(?:mg|mcg|g)\b)"), "0"),
    # "rng" read instead of "mg".
    (re.compile(r"(?<=\d)\s?rng\b"), "mg"),
    # European decimal comma: "0,5 g" -> "0.5 g" (but keep thousands like "1,200 mg").
    (re.compile(r"(?<=\d),(?=\d{1,2}(?!\d))"), "."),
    # Thousands separators before a unit: "1,200 mg" -> "1200 mg" (not "(322,471)" code lists).
    (re.compile(r"(?<=\d),(?=\d{3}\s*(?:mg|g|kcal|kj|cal|ml)\b)", re.IGNORECASE), ""),
    # "gm" / "gms" used for grams on many Indian labels.
    (re.compile(r"(?<=\d)\s?gms?\b", re.IGNORECASE), "g"),
]


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    text = text.translate(_DASHES).translate(_QUOTES).replace("µg", "mcg").replace("μg", "mcg")
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    for pattern, repl in _RULES:
        text = pattern.sub(repl, text)
    lines = [re.sub(r"[  ]+", " ", line).strip(" |") for line in text.split("\n")]
    # Collapse runs of blank lines to a single blank line (a meaningful section break).
    out: list[str] = []
    for line in lines:
        if line or (out and out[-1]):
            out.append(line)
    return "\n".join(out).strip()


def contains_term(haystack: str, term: str) -> bool:
    """Whole-word, case-insensitive phrase match ("nut" does not match "coconut")."""
    return re.search(rf"(?<![a-z]){re.escape(term)}(?![a-z])", haystack, re.IGNORECASE) is not None


def find_terms(haystack: str, terms: list[str]) -> list[str]:
    return [t for t in terms if contains_term(haystack, t)]


def nice_case(value: str) -> str:
    """OCR'd labels are often ALL CAPS; turn those into sentence case for display."""
    value = value.strip()
    letters = [c for c in value if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.8:
        return value[:1].upper() + value[1:].lower()
    return value[:1].upper() + value[1:]
