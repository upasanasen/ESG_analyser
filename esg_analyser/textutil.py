"""Normalised page text and word-boundary phrase search.

Short tokens (``gri``, ``e1``, ``iso``, ``s1``) match only as whole tokens.
``category 11`` does not match ``category 110,206``. A future lexicon
(ESG-8) passes extra phrases through :func:`find_phrase` unchanged.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from esg_analyser.models import Hit, Page

_WS = re.compile(r"\s+")
_SUB = str.maketrans(
    {
        "₂": "2",
        "₃": "3",
        "₄": "4",
        "₀": "0",
        "₁": "1",
        "₅": "5",
        "₆": "6",
        "₇": "7",
        "₈": "8",
        "₉": "9",
        "\u00ad": "",
    }
)

_DENSITY = (
    "esrs",
    "csrd",
    "brsr",
    "ngrbc",
    "ifrs s1",
    "ifrs s2",
    "scope 1",
    "scope 2",
    "double materiality",
    "sustainability statement",
    "principle 6",
    "global reporting initiative",
)


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_SUB).lower()
    text = text.replace("\u00a0", " ").replace("’", "'").replace("‘", "'").replace("`", "'")
    return _WS.sub(" ", text).strip()


@lru_cache(maxsize=2048)
def phrase_re(phrase: str) -> re.Pattern[str]:
    parts = normalize(phrase).split()
    if not parts:
        return re.compile(r"(?!x)x")
    body = r"\s+".join(re.escape(part) for part in parts)
    return re.compile(rf"(?<![a-z0-9]){body}(?![a-z0-9])")


def sentence_around(norm: str, start: int, end: int, window: int = 320) -> str:
    left = max(0, start - window)
    right = min(len(norm), end + window)
    chunk = norm[left:right]
    rel = start - left
    dot_l = chunk.rfind(". ", 0, rel)
    if dot_l != -1 and rel - dot_l < 220:
        chunk = chunk[dot_l + 2 :]
        rel -= dot_l + 2
    dot_r = chunk.find(". ", rel)
    if dot_r != -1:
        chunk = chunk[: dot_r + 1]
    return chunk.strip()


def pages_in(pages: list[Page], span: tuple[int, int] | None) -> list[Page]:
    if span is None:
        return pages
    start, end = span
    return [page for page in pages if start <= page.number <= end]


def find_phrase(
    pages: list[Page],
    phrase: str,
    *,
    span: tuple[int, int] | None = None,
    limit: int = 5,
) -> list[Hit]:
    rx = phrase_re(phrase)
    hits: list[Hit] = []
    for page in pages_in(pages, span):
        for match in rx.finditer(page.norm):
            hits.append(
                Hit(
                    phrase=phrase,
                    page=page.number,
                    sentence=sentence_around(page.norm, match.start(), match.end()),
                )
            )
            break
        if len(hits) >= limit:
            break
    return hits


def contains(pages: list[Page], phrase: str, *, span: tuple[int, int] | None = None) -> bool:
    return bool(find_phrase(pages, phrase, span=span, limit=1))


def contains_any(pages: list[Page], phrases: tuple[str, ...] | list[str], *, span=None) -> bool:
    return any(contains(pages, phrase, span=span) for phrase in phrases)


def first_hit(pages: list[Page], phrases: tuple[str, ...] | list[str], *, span=None) -> Hit | None:
    for phrase in phrases:
        hits = find_phrase(pages, phrase, span=span, limit=1)
        if hits:
            return hits[0]
    return None


def sentences(page: Page) -> list[str]:
    parts = re.split(r"(?<=\.)\s+", page.norm)
    return [part.strip() for part in parts if part.strip()]


def analysis_span(pages: list[Page]) -> tuple[int, int, str]:
    """Prefer a dense sustainability section inside a long integrated report.

    A report that is itself a sustainability, ESG or BRSR document stays whole.
    """

    count = len(pages)
    if count == 0:
        return (1, 1, "the full report")
    if count <= 40:
        return (1, count, "the full report")

    dens = [sum(page.norm.count(term) for term in _DENSITY) for page in pages]
    total = sum(dens)
    if total == 0:
        return (1, count, "the full report")
    runs: list[tuple[int, int, int]] = []
    index = 0
    while index < count:
        if dens[index] < 1:
            index += 1
            continue
        end = index
        while end < count and dens[end] >= 1:
            end += 1
        runs.append((index, end, sum(dens[index:end])))
        index = end
    start, end, mass = max(runs, key=lambda run: run[2])
    length = end - start
    # A long integrated report has one dense block. A report that is itself
    # the sustainability document stays whole. A dense block that begins in
    # the last 40% of the file is an appendix (an IFRS or GRI index), not the report.
    if (
        length >= 10
        and length <= int(count * 0.8)
        and mass / total >= 0.45
        and start <= int(count * 0.6)
    ):
        return (start + 1, end, f"pages {start + 1}–{end} (sustainability section)")
    return (1, count, "the full report")
