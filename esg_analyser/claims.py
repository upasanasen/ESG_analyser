"""Environmental-claim screen aligned with Directive (EU) 2024/825.

Generic consumer claims without evidence are the high-risk class.
A national strategy citation, a third-party rating, a clinical use of the
same adjective, and a company target are different findings.
Evidence tokens are whole words: ``iso`` does not match ``isolation``.
"""

from __future__ import annotations

import re

from esg_analyser.models import Claim, Page
from esg_analyser.textutil import evidence_pages, normalize, original_phrase_re, phrase_re, readable_quote

# Phrases whose appearance we always review. Order is the scan order.
CLAIM_PHRASES = (
    "eco-friendly",
    "environmentally friendly",
    "carbon neutral",
    "climate neutral",
    "net zero",
    "green product",
    "best-in-class",
    "industry leading",
    "most sustainable",
    "climate positive",
    "zero impact",
    "nature positive",
)

_GENERIC = {
    "eco-friendly",
    "environmentally friendly",
    "green product",
    "climate positive",
    "zero impact",
}
_TARGET = {"net zero", "carbon neutral", "climate neutral", "nature positive"}
_SUPERLATIVE = {"best-in-class", "industry leading", "most sustainable"}

_NATIONAL = re.compile(
    r"\b("
    r"uae's?\s+net zero(?:\s+2050)?|"
    r"uae net zero(?:\s+2050)?|"
    r"net zero 2050 (?:strategy|initiative|ambition)|"
    r"climate neutrality target|"
    r"we the uae 2031|"
    r"uae's?\s+(?:vision|ambition)\s+to\s+achieve\s+net zero|"
    r"achieve net zero by 2050|"
    r"department for energy security|"
    r"desnz|"
    r"energy security\s*(?:&|and)\s*net zero"
    r")\b"
)
_THIRD = re.compile(
    r"\b(corporate knights|global 100|msci|sustainalytics|cdp score|access to medicine)\b"
)
_NON_ENV = re.compile(
    r"\b(clinical|trial|trials|patient|patients|cardiometabolic|drug|therapy|dose|tablet)\b"
)
_EVIDENCE = tuple(
    phrase_re(token)
    for token in (
        "limited assurance",
        "reasonable assurance",
        "baseline",
        "scope 1",
        "scope 2",
        "scope 3",
        "tco2e",
        "co2e",
        "sbti",
        "science-based",
        "science based",
        "methodology",
        "verified",
    )
)

DIRECTIVE_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024L0825"
DIRECTIVE_LABEL = "Directive (EU) 2024/825 (in application from 27 September 2026)"


def _evidenced(sentence: str) -> bool:
    return any(pattern.search(sentence) for pattern in _EVIDENCE)


def classify(phrase: str, sentence: str) -> tuple[str, str, str]:
    """Return risk, claim type, reason."""

    sentence = normalize(sentence)
    evidenced = _evidenced(sentence)
    if _NON_ENV.search(sentence) and phrase in _SUPERLATIVE | _GENERIC:
        return (
            "Info",
            "Non-environmental use",
            "The words sit in a product, clinical or patient sentence, so they are not scored as an environmental claim.",
        )
    if phrase in {"net zero", "climate neutral", "carbon neutral"} and _NATIONAL.search(sentence):
        return (
            "Info",
            "National strategy citation",
            "The sentence cites a national target such as UAE Net Zero 2050. That is not, by itself, the company's own claim.",
        )
    if _THIRD.search(sentence) and phrase in _SUPERLATIVE | _TARGET:
        return (
            "Low",
            "Third-party rating",
            "The sentence cites an external rating or index. Keep the source next to the score.",
        )
    if phrase in _GENERIC:
        if evidenced:
            return (
                "Medium",
                "Generic environmental claim",
                "Directive (EU) 2024/825 treats vague claims such as eco-friendly as high risk in consumer marketing. This sentence has some evidence nearby; still replace the adjective with the measured fact.",
            )
        return (
            "High",
            "Generic environmental claim",
            "A generic environmental claim appears without a baseline, method, boundary or assurance in the same sentence. Directive (EU) 2024/825 has applied to consumer claims since 27 September 2026.",
        )
    if phrase in _TARGET:
        if evidenced:
            return (
                "Low",
                "Company target",
                "The target sits with a scope, baseline, method or assurance reference in the same sentence.",
            )
        return (
            "Medium",
            "Company target",
            "This reads as the company's own target. The sentence does not show a baseline, method or assurance reference.",
        )
    if phrase in _SUPERLATIVE:
        if evidenced:
            return ("Low", "Superlative", "A superlative appears with some quantitative or assurance context.")
        return (
            "Medium",
            "Superlative",
            "A superlative environmental comparison needs the peer set, the metric and the period.",
        )
    return ("Medium", "Environmental claim", "Review the sentence against the evidence next to it.")


def find_claims(pages: list[Page], *, limit_per_phrase: int = 3) -> list[Claim]:
    found: list[Claim] = []
    seen: set[tuple[str, int, str]] = set()
    for phrase in CLAIM_PHRASES:
        rx = original_phrase_re(phrase)
        kept = 0
        for page in evidence_pages(pages):
            if kept >= limit_per_phrase:
                break
            for match in rx.finditer(page.text or ""):
                sentence = readable_quote(page.text, match.start(), match.end())
                key = (phrase, page.number, sentence[:80])
                if key in seen:
                    continue
                seen.add(key)
                risk, claim_type, reason = classify(phrase, sentence)
                found.append(
                    Claim(
                        risk=risk,
                        claim_type=claim_type,
                        phrase=phrase,
                        page=page.number,
                        sentence=sentence,
                        reason=reason,
                    )
                )
                kept += 1
                if kept >= limit_per_phrase:
                    break
    return found


def overall_claim_risk(claims: list[Claim]) -> str:
    risks = {claim.risk for claim in claims}
    if "High" in risks:
        return "High"
    if "Medium" in risks:
        return "Medium"
    return "Low"
