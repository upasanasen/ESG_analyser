"""Detect a real IFRS S1 / IFRS S2 claim.

``S1+S2`` and ``Scope 1+2`` are emissions-scope shorthand, not the ISSB
standards. Bare ``ISSB`` is the board, not a claim that the report applies
IFRS S1. ``IFRS S1 and S2`` and ``(IFRS) S1`` are claims.
"""

from __future__ import annotations

import re

from esg_analyser.models import Hit, Page
from esg_analyser.textutil import evidence_pages, quote_from_page, readable_quote

_IFRS = r"(?:ifrs|international financial reporting standards)"
_S1 = re.compile(
    rf"(?<![a-z0-9]){_IFRS}\s*\)?\s*(?:standard\s*)?s\s*1(?![0-9])",
    re.I,
)
_S2 = re.compile(
    rf"(?<![a-z0-9]){_IFRS}\s*\)?\s*(?:standard\s*)?s\s*2(?![0-9])",
    re.I,
)
_PAIR = re.compile(
    rf"(?<![a-z0-9]){_IFRS}\s*\)?\s*(?:standards?\s*)?s\s*1\s*(?:and|&|/|,)\s*(?:ifrs\s*)?s\s*2(?![0-9])",
    re.I,
)
_ISS_PAIR = re.compile(
    r"(?<![a-z0-9])(?:ifrs\s+)?sustainability disclosure standards?\s*\(?\s*s\s*1\s*(?:and|&|/)\s*s\s*2",
    re.I,
)
_SCOPE_PAIR = re.compile(r"\bscope\s*1\s*[+&/]\s*(?:scope\s*)?2\b", re.I)
_BARE_S_PAIR = re.compile(r"(?<![a-z0-9])s\s*1\s*[+&/]\s*s\s*2(?![0-9])", re.I)


def _page_claim(page: Page, which: str) -> re.Match[str] | None:
    text = page.text or page.norm
    if which == "s1":
        return _S1.search(text) or _PAIR.search(text) or _ISS_PAIR.search(text)
    return _S2.search(text) or _PAIR.search(text) or _ISS_PAIR.search(text)


def claims_ifrs(pages: list[Page], which: str) -> Hit | None:
    """Return the first body-page hit for IFRS S1 or S2, else a contents hit."""

    ordered = evidence_pages(pages) + [page for page in pages if page not in evidence_pages(pages)]
    seen: set[int] = set()
    for page in ordered:
        if page.number in seen:
            continue
        seen.add(page.number)
        match = _page_claim(page, which)
        if not match:
            continue
        quote = readable_quote(page.text, match.start(), match.end()) or quote_from_page(page, match.group(0))
        return Hit(phrase=f"ifrs {which}", page=page.number, sentence=quote)
    return None


def looks_like_scope_pair(text: str) -> bool:
    return bool(_SCOPE_PAIR.search(text) or _BARE_S_PAIR.search(text))
