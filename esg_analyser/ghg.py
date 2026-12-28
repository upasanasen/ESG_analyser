"""Pull GHG figures, target years and assurance statements, with the page.

This is an extraction, not a keyword score. GHG Protocol's corporate suite
is under revision (consultation targeted for Q2 2027); figures are read as
reported, not as a judgement against a future standard.
"""

from __future__ import annotations

import re

from esg_analyser.models import Fact, Page
from esg_analyser.textutil import evidence_pages, original_sentences, readable_quote

_SCOPE = re.compile(r"\bscope\s*([123])\b", re.I)
# At least two digits, or a thousands separator, so "scope 3" plus a nearby
# "co2e" cannot become the figure 3.
_NUMBER = re.compile(
    r"(?<![,\d])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{2,}(?:\.\d+)?)\s*"
    r"(million|mn|billion|bn|thousand|kt|mt|tonnes|tons|t)?\s*"
    r"(tco2e|t co2e|co2e|tonnes of co2e)",
    re.I,
)
_NET_ZERO = re.compile(r"\bnet[\s-]?zero\b[^.]{0,40}?\b(20\d{2})\b", re.I)
_BASE = re.compile(
    r"\b(?:base year|baseline year)\b(?:\s+(?:of|is|was))?\s*(?:[:\-–]\s*)?(19\d{2}|20\d{2})\b"
    r"|\b(19\d{2}|20\d{2})\s+(?:base year|baseline year|baseline)\b"
    r"|\bbaseline\b(?:\s+(?:of|year|is|was))?\s*(?:[:\-–]\s*)?(19\d{2}|20\d{2})\b",
    re.I,
)
_TABLE_HEADER = re.compile(
    r"\b(target year|baseline year|baseline value|sbti target|unit scope|target value)\b",
    re.I,
)
_NATIONAL_NET_ZERO = re.compile(
    r"\b("
    r"uae's?\s+net[\s-]?zero|"
    r"uae net[\s-]?zero|"
    r"department for energy security|"
    r"\bdesnz\b|"
    r"energy security\s*(?:&|and)\s*net[\s-]?zero|"
    r"national(?:ly)?\s+net[\s-]?zero|"
    r"uae's?\s+(?:vision|ambition)\s+to\s+achieve\s+net[\s-]?zero|"
    r"net[\s-]?zero\s+2050\s+(?:strategy|initiative|ambition)|"
    r"achieve net[\s-]?zero by 2050|"
    r"uae's?\s+net[\s-]?zero by 2050|"
    r"aligned with the uae"
    r")\b",
    re.I,
)
_LIMITED = re.compile(
    r"\b("
    r"limited assurance(?:\s+(?:engagement|opinion|report|conclusion|statement))?|"
    r"independent(?:\s+auditor'?s)?\s+limited assurance|"
    r"auditor'?s limited assurance"
    r")\b",
    re.I,
)
_REASONABLE = re.compile(
    r"\b("
    r"reasonable assurance(?:\s+(?:engagement|opinion|report|obtained))?|"
    r"type of assurance obtained[:\s]+reasonable"
    r")\b",
    re.I,
)
_REASONABLE_BOILERPLATE = re.compile(
    r"("
    r"than for a reasonable assurance|"
    r"had a reasonable assurance engagement been performed|"
    r"less in extent than.{0,40}reasonable assurance|"
    r"obtain reasonable assurance (?:about|on) whether|"
    r"reasonable assurance that the (?:grants|financial statements)|"
    r"could reasonably be"
    r")",
    re.I,
)
_FINANCIAL_AUDIT = re.compile(
    r"\b(financial statements|true and fair|free from material misstatement|esef regulation)\b",
    re.I,
)
_SUSTAINABILITY_CONTEXT = re.compile(
    r"\b(sustainab|esrs|brsr|ghg|climate|environment|non-financial|non financial|"
    r"assurance obtained|assurance opinion|assurance engagement|assurance report|"
    r"scope\s*[123]|esg)\w*",
    re.I,
)
_ASSESSMENT = re.compile(r"\bassessment or assurance\b", re.I)
_TRAINING = re.compile(r"\b(familiarisation|familiarization|training programme|training program)\b", re.I)
_FUTURE_ASSURANCE = re.compile(
    r"\b(will be|will conduct|will obtain|planned|forthcoming|available in h[12]|in 202[5-9])\b",
    re.I,
)


def _unit_value(sentence: str) -> str:
    match = _NUMBER.search(sentence)
    if not match:
        return ""
    number, scale, unit = match.group(1), match.group(2) or "", match.group(3)
    return " ".join(part for part in (number, scale, unit) if part).strip()


def _base_year(sentence: str) -> str:
    if _TABLE_HEADER.search(sentence) and sentence.count(" ") > 8:
        # Column headings such as "target year baseline year 2024 baseline value".
        if not re.search(r"\b(our|the|from|against|versus|vs\.?|compared)\b", sentence, re.I):
            return ""
    match = _BASE.search(sentence)
    if not match:
        return ""
    return next(group for group in match.groups() if group)


def _assurance_level(sentence: str) -> str:
    if _TRAINING.search(sentence):
        return ""
    if _FUTURE_ASSURANCE.search(sentence) and not re.search(r"\b(was|were|obtained|issued|provided|conducted)\b", sentence, re.I):
        return ""
    if _LIMITED.search(sentence):
        return "limited"
    if _ASSESSMENT.search(sentence):
        return "assessment or assurance"
    if not _REASONABLE.search(sentence):
        return ""
    if _REASONABLE_BOILERPLATE.search(sentence):
        return ""
    if _FINANCIAL_AUDIT.search(sentence) and not _SUSTAINABILITY_CONTEXT.search(sentence):
        return ""
    if not _SUSTAINABILITY_CONTEXT.search(sentence) and "assurance obtained" not in sentence.lower():
        return ""
    return "reasonable"


def extract_facts(pages: list[Page], span: tuple[int, int] | None = None) -> list[Fact]:
    facts: list[Fact] = []
    seen: set[tuple[str, str]] = set()
    pool = evidence_pages(pages) if span is None else [page for page in evidence_pages(pages) if span[0] <= page.number <= span[1]]
    if span is not None and not pool:
        pool = [page for page in pages if span[0] <= page.number <= span[1]]

    def add(kind: str, label: str, value: str, page: int, sentence: str) -> None:
        key = (kind, value.lower())
        if not value or key in seen:
            return
        seen.add(key)
        facts.append(Fact(kind, label, value, page, sentence[:500]))

    # Prefer a later, real assurance report over an early contents mention.
    assurance_hits: list[tuple[int, str, str, int]] = []

    for page in pool:
        raw_sentences = original_sentences(page) or [page.text]
        for sentence in raw_sentences:
            for match in _SCOPE.finditer(sentence):
                value = _unit_value(sentence)
                if value:
                    scope = match.group(1)
                    add(f"scope_{scope}", f"Scope {scope}", value, page.number, sentence)
            zero = _NET_ZERO.search(sentence)
            if zero and not _NATIONAL_NET_ZERO.search(sentence):
                add("net_zero_year", "Net-zero year", zero.group(1), page.number, sentence)
            year = _base_year(sentence)
            if year:
                add("base_year", "Base year", year, page.number, sentence)
            level = _assurance_level(sentence)
            if level:
                quote = sentence
                needle = "limited assurance" if level == "limited" else (
                    "reasonable assurance" if level == "reasonable" else level
                )
                idx = sentence.lower().find(needle)
                if idx != -1:
                    quote = readable_quote(sentence, idx, idx + len(needle)) or sentence
                assurance_hits.append((0 if level == "limited" else 1, level, quote, page.number))

    # Limited wins over a boilerplate "reasonable" on the same engagement.
    levels = {item[1] for item in assurance_hits}
    if "limited" in levels and "reasonable" in levels:
        assurance_hits = [item for item in assurance_hits if item[1] != "reasonable"]
    # Keep the last (usually the assurance report), not a contents line.
    chosen: dict[str, tuple[str, str, int]] = {}
    for _rank, level, quote, page_no in assurance_hits:
        chosen[level] = (level, quote, page_no)
    for level, quote, page_no in chosen.values():
        add("assurance", "Assurance", level, page_no, quote)
    return facts
