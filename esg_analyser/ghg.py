"""Pull GHG figures, target years and assurance statements, with the page.

This is an extraction, not a keyword score. GHG Protocol's corporate suite
is under revision (consultation targeted for Q2 2027); figures are read as
reported, not as a judgement against a future standard.
"""

from __future__ import annotations

import re

from esg_analyser.models import Fact, Page
from esg_analyser.textutil import pages_in, sentences

_SCOPE = re.compile(r"\bscope\s*([123])\b")
# At least two digits, or a thousands separator, so "scope 3" plus a nearby
# "co2e" cannot become the figure 3.
_NUMBER = re.compile(
    r"(?<![,\d])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{2,}(?:\.\d+)?)\s*"
    r"(million|mn|billion|bn|thousand|kt|mt|tonnes|tons|t)?\s*"
    r"(tco2e|t co2e|co2e|tonnes of co2e)"
)
_NET_ZERO = re.compile(r"\bnet zero\b[^.]{0,40}?\b(20\d{2})\b")
_BASE = re.compile(r"\b(?:base year|baseline year|baseline)\b[^.]{0,30}?\b(19\d{2}|20\d{2})\b")
_ASSURANCE = (
    ("reasonable", re.compile(r"\breasonable assurance\b")),
    ("limited", re.compile(r"\blimited assurance\b")),
    ("assessment or assurance", re.compile(r"\bassessment or assurance\b")),
)


def _unit_value(sentence: str) -> str:
    match = _NUMBER.search(sentence)
    if not match:
        return ""
    number, scale, unit = match.group(1), match.group(2) or "", match.group(3)
    return " ".join(part for part in (number, scale, unit) if part).strip()


def extract_facts(pages: list[Page], span: tuple[int, int] | None = None) -> list[Fact]:
    facts: list[Fact] = []
    seen: set[tuple[str, str]] = set()

    def add(kind: str, label: str, value: str, page: int, sentence: str) -> None:
        key = (kind, value.lower())
        if not value or key in seen:
            return
        seen.add(key)
        facts.append(Fact(kind, label, value, page, sentence[:500]))

    for page in pages_in(pages, span):
        for sentence in sentences(page):
            for match in _SCOPE.finditer(sentence):
                value = _unit_value(sentence)
                if value:
                    scope = match.group(1)
                    add(f"scope_{scope}", f"Scope {scope}", value, page.number, sentence)
            zero = _NET_ZERO.search(sentence)
            if zero and not re.search(r"\buae net zero\b", sentence):
                add("net_zero_year", "Net-zero year", zero.group(1), page.number, sentence)
            base = _BASE.search(sentence)
            if base:
                add("base_year", "Base year", base.group(1), page.number, sentence)
            for level, pattern in _ASSURANCE:
                if not pattern.search(sentence):
                    continue
                # Skip training agendas that merely mention the phrase.
                if re.search(r"\b(familiarisation|familiarization|training programme|training program)\b", sentence):
                    continue
                # A financial-statement audit also says "reasonable assurance".
                # Keep it when the sentence is about the sustainability report or is
                # the BRSR field "type of assurance obtained".
                if level == "reasonable" and not re.search(
                    r"\b(sustainab|esrs|brsr|ghg|climate|environment|non-financial|non financial|assurance obtained|assurance opinion|assurance engagement|assurance report)\w*",
                    sentence,
                ):
                    continue
                add("assurance", "Assurance", level, page.number, sentence)
    return facts
