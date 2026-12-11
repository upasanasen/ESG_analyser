"""SEBI BRSR detection and BRSR Core attribute coverage.

Thresholds follow the SEBI LODR Master Circular as updated on 30 January 2026,
which incorporates circular SEBI/HO/CFD/CFD-PoD-1/P/CIR/2025/42 of 28 March 2025.
"""

from __future__ import annotations

import re

from esg_analyser.models import BrsrResult, CoreKpi, Page
from esg_analyser.textutil import contains, sentences

MASTER_CIRCULAR = "https://www.sebi.gov.in/sebi_data/attachdocs/jan-2026/1769776024792.pdf"
CIRCULAR_2025_42 = (
    "https://www.sebi.gov.in/legal/circulars/mar-2025/"
    "measures-to-facilitate-ease-of-doing-business-with-respect-to-framework-for-assurance-or-assessment-"
    "esg-disclosures-for-value-chain-and-introduction-of-voluntary-disclosure-on-green-credits_93102.html"
)

PRINCIPLES = {
    "P1": "Businesses should conduct and govern themselves with integrity, and in a manner that is ethical, transparent and accountable",
    "P2": "Businesses should provide goods and services in a manner that is sustainable and safe",
    "P3": "Businesses should respect and promote the well-being of all employees, including those in their value chains",
    "P4": "Businesses should respect the interests of and be responsive to all its stakeholders",
    "P5": "Businesses should respect and promote human rights",
    "P6": "Businesses should respect and make efforts to protect and restore the environment",
    "P7": "Businesses, when engaging in influencing public and regulatory policy, should do so in a manner that is responsible and transparent",
    "P8": "Businesses should promote inclusive growth and equitable development",
    "P9": "Businesses should engage with and provide value to their consumers in a responsible manner",
}

# Attribute, distinctive phrases, whether a number is expected.
CORE_ATTRIBUTES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Greenhouse gas footprint", ("scope 1", "scope 2", "ghg emission")),
    ("Water footprint", ("water consumption", "water withdrawal", "water discharge")),
    ("Energy footprint", ("energy consumed", "renewable energy", "energy intensity")),
    ("Circularity and waste", ("waste generated", "plastic waste", "e-waste", "hazardous waste")),
    ("Employee wellbeing and safety", ("ltifr", "lost time injury", "fatalities", "safety related incidents")),
    ("Gender diversity", ("wages paid to females", "gross wages paid to women", "posh", "sexual harassment")),
    ("Inclusive development", ("msme", "small producers", "smaller towns", "job creation")),
    ("Customers and suppliers", ("accounts payable", "data breach", "cyber security")),
    ("Open-ness of business", ("related part", "trading houses", "concentration of purchases", "open-ness of business")),
)

_LABEL_NUMBER = re.compile(r"\b(?:scope|principle|section|question)\s+\d+\b")
_YEAR = re.compile(r"^(?:19|20)\d{2}$")
_MEASURE = re.compile(
    r"(?<![,\d])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{2,}(?:\.\d+)?)\s*"
    r"(%|percent|tco2e|co2e|kl|mt|gj|mwh|kwh|mn|million|tonnes|tons)?"
)


def is_brsr(pages: list[Page]) -> bool:
    return contains(pages, "brsr") or contains(pages, "business responsibility and sustainability") or contains(pages, "ngrbc")


def _section(pages: list[Page], letter: str, companion: str) -> bool:
    rx = re.compile(rf"\bsection\s+{letter}\b")
    for page in pages:
        if rx.search(page.norm) and companion in page.norm:
            return True
        if companion in page.norm and f"section {letter}" in page.norm:
            return True
    # A contents line often splits the heading. Accept the companion phrase alone
    # when the document is already a BRSR.
    return contains(pages, companion)


def _principle_present(pages: list[Page], number: int, description: str) -> bool:
    label = phrase_number = f"principle {number}"
    if contains(pages, label):
        return True
    fragment = description.split(",")[0].lower()
    # Use a distinctive slice of the official principle text.
    snippet = description.lower()[20:70]
    return any(snippet[:40] in page.norm for page in pages)


def _measurement(sentence: str) -> str:
    """A reported quantity, not a year, a principle number, or a list marker."""

    cleaned = _LABEL_NUMBER.sub(" ", sentence)
    for match in _MEASURE.finditer(cleaned):
        raw = match.group(1).replace(",", "")
        if _YEAR.match(raw):
            continue
        if "," in match.group(1) or match.group(2) or len(raw) >= 4:
            return match.group(1)
    return ""


def _core_row(pages: list[Page], attribute: str, phrases: tuple[str, ...]) -> CoreKpi:
    for page in pages:
        for sentence in sentences(page):
            if not any(phrase in sentence for phrase in phrases):
                continue
            number = _measurement(sentence)
            status = "Disclosed" if number else "Mentioned"
            return CoreKpi(attribute, status, page.number, sentence[:400], number)
    return CoreKpi(attribute, "Not found", None, "", "")


def assess_brsr(pages: list[Page]) -> BrsrResult:
    detected = is_brsr(pages)
    sections = {
        "A General disclosures": False,
        "B Management and process": False,
        "C Principle-wise performance": False,
    }
    principles = {key: False for key in PRINCIPLES}
    core: list[CoreKpi] = []
    if detected:
        sections = {
            "A General disclosures": _section(pages, "a", "general disclosures"),
            "B Management and process": _section(pages, "b", "management and process"),
            "C Principle-wise performance": _section(pages, "c", "principle-wise")
            or _section(pages, "c", "principle wise"),
        }
        for index, (key, text) in enumerate(PRINCIPLES.items(), start=1):
            principles[key] = _principle_present(pages, index, text)
        core = [_core_row(pages, name, phrases) for name, phrases in CORE_ATTRIBUTES]
    found = sum(1 for row in core if row.status != "Not found")
    coverage = round(100 * found / len(CORE_ATTRIBUTES)) if detected else 0
    value_chain = detected and (
        contains(pages, "value chain") or contains(pages, "upstream") and contains(pages, "downstream")
    )
    return BrsrResult(detected, sections, principles, core, bool(value_chain), coverage)
