"""Normalised page text and word-boundary phrase search.

Short tokens (``gri``, ``e1``, ``iso``, ``s1``) match only as whole tokens.
``category 11`` does not match ``category 110,206``. A future lexicon
(ESG-8) passes extra phrases through :func:`find_phrase` unchanged.

Quotes keep the PDF's original casing and start on a word or sentence
boundary. Table-of-contents, index and other navigation pages are not
used as evidence.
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
_CONTROL = dict.fromkeys(
    ch for ch in range(32) if ch not in (9, 10, 13)
)
_CONTROL.update({0x7F: None, 0xA0: " "})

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

_NAV_HEADING = re.compile(
    r"\b(table of contents|contents|content index|gri content index|"
    r"esrs index|disclosure index|sasb index|appendix(?:es)? index|"
    r"list of figures|list of tables)\b"
)
_PAGE_REF = re.compile(
    r"\b(?:pages?|p\.)\s*\d{1,3}(?:\s*[-–]\s*\d{1,3})?\b",
    re.I,
)
_DOT_LEADER = re.compile(r"(?:\.\s*){4,}|…{2,}|·{3,}")
_LINE_ENDS_PAGE = re.compile(r"\S.+\s+\d{1,3}\s*$")
_INDEX_TOKEN = re.compile(
    r"\b(?:esrs\s+)?(?:e|s|g)\d(?:-\d+)?\b|\b(?:bp|gov|sbm|iro|gdr)-\d+\b",
    re.I,
)


def clean_extracted(text: str) -> str:
    """Drop PDF control glyphs that otherwise glue onto quotes."""

    text = text.replace("\u00ad", "").replace("\u00a0", " ")
    text = text.translate(_CONTROL)
    text = text.replace("\u200b", "").replace("\ufeff", "")
    return text


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", clean_extracted(text)).translate(_SUB).lower()
    text = text.replace("\u00a0", " ").replace("’", "'").replace("‘", "'").replace("`", "'")
    return _WS.sub(" ", text).strip()


@lru_cache(maxsize=2048)
def phrase_re(phrase: str) -> re.Pattern[str]:
    parts = normalize(phrase).split()
    if not parts:
        return re.compile(r"(?!x)x")
    body = r"\s+".join(re.escape(part) for part in parts)
    return re.compile(rf"(?<![a-z0-9]){body}(?![a-z0-9])")


@lru_cache(maxsize=2048)
def original_phrase_re(phrase: str) -> re.Pattern[str]:
    parts = normalize(phrase).split()
    if not parts:
        return re.compile(r"(?!x)x")
    body = r"\s+".join(re.escape(part) for part in parts)
    return re.compile(rf"(?<![A-Za-z0-9]){body}(?![A-Za-z0-9])", re.I)


@lru_cache(maxsize=4096)
def is_navigation_page(page: Page) -> bool:
    """True for contents, index, glossary and other pages that only point elsewhere."""

    raw = page.text or ""
    norm = page.norm or ""
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    if not lines:
        return False

    numbered = sum(1 for line in lines if _LINE_ENDS_PAGE.search(line) and len(line) < 110)
    leaders = len(_DOT_LEADER.findall(raw)) + raw.count("\x08")
    page_refs = len(_PAGE_REF.findall(raw))
    index_tokens = len(_INDEX_TOKEN.findall(raw))
    # Running headers often repeat the word "Contents". Only the opening of the
    # page can identify a contents or index title.
    head = norm[:280]
    isolated_numbers = len(re.findall(r"(?<!\d)\d{1,3}(?!\d)", norm))
    title_contents = bool(re.search(r"\b(table of contents|contents)\b", head))
    title_index = bool(
        re.search(
            r"\b(gri(?: and un sdgs)? index|sasb index|content index|disclosure index|esrs index)\b",
            head,
        )
    )
    title_glossary = bool(re.search(r"\b(glossary|definitions and abbreviations|list of abbreviations)\b", head))
    prose_lines = sum(1 for line in lines if len(line) >= 70)
    # A running header that repeats "Contents" is not a contents page.
    # Body pages and GHG tables also contain many short numeric lines.
    metric_table = bool(re.search(r"(tco2e|t co2e|co2eq|co2e|tonnes co2|tons co2|financed emissions)", norm))

    if title_contents and (numbered >= 4 or leaders >= 3) and not (metric_table and prose_lines >= 4):
        return True
    if title_contents and isolated_numbers >= 8 and prose_lines < 4 and not metric_table:
        return True
    if title_index and (page_refs >= 2 or isolated_numbers >= 8 or "indicator" in head or "disclosure" in head):
        return True
    if title_glossary:
        return True
    if leaders >= 8 and numbered >= 5:
        return True
    if len(lines) >= 10 and numbered / max(len(lines), 1) >= 0.45 and (title_contents or page_refs >= 3):
        return True
    # An ESRS disclosure index lists datapoint names against page pointers.
    if page_refs >= 8 and index_tokens >= 6:
        return True
    page_only_lines = sum(1 for line in lines if re.fullmatch(r"\d{1,3}", line))
    esrs_heads = len(re.findall(r"\besrs\s+(?:2|[esg]\d)\b", norm))
    if page_only_lines >= 6 and esrs_heads >= 4 and not metric_table:
        return True
    # Contents spreads put many page numbers on their own lines. A disclosure
    # table may also put each figure on its own line.
    if page_only_lines >= 20 and not metric_table and prose_lines < 6:
        return True
    if re.search(r"\bgri standard(?:/ other source)?\b", norm[:500]) and (
        "disclosure" in norm[:500] or "location" in norm[:500]
    ):
        return True
    acronym_lines = sum(
        1
        for line in lines
        if re.fullmatch(r"[A-Z][A-Z&/.-]{1,9}", line) and not re.search(r"\d", line)
    )
    if acronym_lines >= 10 and lines and re.fullmatch(r"[A-Z]{2,6}", lines[0]):
        return True
    # Some reports open with a contents spread that never uses the word contents.
    if page.number <= 3 and isolated_numbers >= 15 and len(norm) < 2800 and numbered >= 3:
        return True
    return False


def content_pages(pages: list[Page]) -> list[Page]:
    kept = [page for page in pages if not is_navigation_page(page)]
    return kept or list(pages)


def _word_boundary_left(text: str, index: int) -> int:
    index = max(0, min(index, len(text)))
    while index > 0 and (text[index - 1].isalnum() or text[index - 1] in {"'", "’", "-"}):
        index -= 1
    return index


def _word_boundary_right(text: str, index: int) -> int:
    index = max(0, min(index, len(text)))
    while index < len(text) and (text[index].isalnum() or text[index] in {"'", "’", "-"}):
        index += 1
    return index


def _strip_leading_junk(quote: str) -> str:
    quote = quote.strip(" \t\r\n-–—•·|;,")
    # Footnote markers and leftover page numbers at the start of a quote.
    quote = re.sub(r"^(?:\d{1,3}[\).\:]?\s+)+", "", quote)
    quote = re.sub(r"^(?:page\s+)?\d{1,3}\s*[|]\s*", "", quote, flags=re.I)
    return quote.strip(" \t\r\n-–—•·|;,")


def readable_quote(text: str, start: int, end: int, window: int = 320) -> str:
    """A readable slice of original page text around a match."""

    if not text:
        return ""
    start = _word_boundary_left(text, start)
    end = _word_boundary_right(text, end)
    left = max(0, start - window)
    right = min(len(text), end + window)
    chunk = text[left:right]
    rel = start - left

    # Prefer a sentence boundary when one sits nearby.
    sentence_left = max(
        chunk.rfind(". ", 0, rel),
        chunk.rfind(".\n", 0, rel),
        chunk.rfind("? ", 0, rel),
        chunk.rfind("! ", 0, rel),
    )
    if sentence_left != -1 and rel - sentence_left < 280:
        chunk = chunk[sentence_left + 1 :]
    else:
        prefix = text[max(0, start - 220) : start]
        cut = max(prefix.rfind(". "), prefix.rfind(".\n"), prefix.rfind("\n\n"), prefix.rfind("\n"))
        if cut != -1:
            chunk = text[max(0, start - 220) + cut + 1 : right]
        else:
            chunk = text[start:right]

    stop = re.search(r"[.!?](?:\s|$)", chunk[max(0, end - start) :])
    if stop:
        chunk = chunk[: max(0, end - start) + stop.end()]
    quote = _WS.sub(" ", chunk).strip()
    quote = _strip_leading_junk(quote)
    if quote and quote[0].islower():
        # Keep original casing; only drop a leftover mid-word fragment.
        quote = _strip_leading_junk(quote)
    return quote[:500]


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
    return _strip_leading_junk(chunk.strip())


def quote_from_page(page: Page, phrase: str) -> str:
    match = original_phrase_re(phrase).search(page.text or "")
    if match:
        return readable_quote(page.text, match.start(), match.end())
    match = phrase_re(phrase).search(page.norm)
    if match:
        return sentence_around(page.norm, match.start(), match.end())
    return ""


def pages_in(pages: list[Page], span: tuple[int, int] | None) -> list[Page]:
    if span is None:
        return pages
    start, end = span
    return [page for page in pages if start <= page.number <= end]


def evidence_pages(pages: list[Page], span: tuple[int, int] | None = None) -> list[Page]:
    return content_pages(pages_in(pages, span))


def find_phrase(
    pages: list[Page],
    phrase: str,
    *,
    span: tuple[int, int] | None = None,
    limit: int = 5,
    evidence: bool = False,
) -> list[Hit]:
    rx = phrase_re(phrase)
    pool = evidence_pages(pages, span) if evidence else pages_in(pages, span)
    hits: list[Hit] = []
    for page in pool:
        match = rx.search(page.norm)
        if not match:
            continue
        quote = quote_from_page(page, phrase) or sentence_around(page.norm, match.start(), match.end())
        hits.append(Hit(phrase=phrase, page=page.number, sentence=quote))
        if len(hits) >= limit:
            break
    if evidence and not hits:
        # Never treat a contents line as evidence.
        return []
    return hits


def contains(pages: list[Page], phrase: str, *, span: tuple[int, int] | None = None) -> bool:
    return bool(find_phrase(pages, phrase, span=span, limit=1))


def contains_any(pages: list[Page], phrases: tuple[str, ...] | list[str], *, span=None) -> bool:
    return any(contains(pages, phrase, span=span) for phrase in phrases)


def first_hit(pages: list[Page], phrases: tuple[str, ...] | list[str], *, span=None, evidence: bool = False) -> Hit | None:
    for phrase in phrases:
        hits = find_phrase(pages, phrase, span=span, limit=1, evidence=evidence)
        if hits:
            return hits[0]
    return None


def sentences(page: Page) -> list[str]:
    parts = re.split(r"(?<=\.)\s+", page.norm)
    return [part.strip() for part in parts if part.strip()]


def original_sentences(page: Page) -> list[str]:
    text = _WS.sub(" ", page.text or "").strip()
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [_strip_leading_junk(part) for part in parts if part.strip()]


_ISSB_TERMS = (
    "ifrs s1",
    "ifrs s2",
    "issb",
    "sustainability review",
    "esg summary",
    "esg report",
    "sustainability report",
    "sustainability statement",
    "climate-related",
    "climate related",
    "financed emissions",
    "scope 1",
    "scope 2",
    "scope 3",
    "tcfd",
    "transition plan",
    "scenario analysis",
    "net zero",
    "net-zero",
)


def issb_selection(pages: list[Page]) -> tuple[list[Page], tuple[int, int], str]:
    """Pages that carry sustainability, climate or ISSB disclosures.

    A standalone sustainability, ESG or IFRS S1/S2 report stays whole.
    An integrated annual report keeps the relevant chapters rather than
    every page between the first and last climate mention.
    """

    count = len(pages)
    if count == 0:
        return [], (1, 1), "the full report"
    head = " ".join((page.norm or "")[:400] for page in pages[:4])
    standalone = any(
        token in head
        for token in (
            "sustainability report",
            "esg report",
            "ifrs s1",
            "ifrs s2",
            "issb report",
            "s1 and s2",
        )
    )
    if count <= 40 or standalone:
        return list(pages), (1, count), "the full report"

    dens = []
    header_hits = []
    for index, page in enumerate(pages):
        if is_navigation_page(page):
            dens.append(0)
            continue
        dens.append(sum((page.norm or "").count(term) for term in _ISSB_TERMS))
        header = (page.norm or "")[:220]
        if header.startswith("notes to the consolidated financial statements") and dens[-1] < 6:
            dens[-1] = 0
            continue
        if any(token in header for token in ("sustainability review", "esg summary", "sustainability statement", "ifrs s1", "ifrs s2")):
            header_hits.append(index)
    relevant = [index for index, score in enumerate(dens) if score >= 3]
    if len(relevant) < 3:
        relevant = [index for index, score in enumerate(dens) if score >= 2]
    relevant = sorted(set(relevant) | set(header_hits))
    if not relevant:
        return list(pages), (1, count), "the full report"

    selected = set(relevant)
    for left, right in zip(relevant, relevant[1:]):
        if 0 < right - left <= 12:
            selected.update(range(left, right + 1))
    chosen = [pages[index] for index in sorted(selected) if not is_navigation_page(pages[index])]
    if not chosen:
        return list(pages), (1, count), "the full report"
    start = chosen[0].number
    end = chosen[-1].number
    if len(chosen) >= int(count * 0.85):
        return list(pages), (1, count), "the full report"
    return chosen, (start, end), f"{_page_ranges([page.number for page in chosen])} (sustainability and climate section)"


def _page_ranges(numbers: list[int]) -> str:
    if not numbers:
        return "pages"
    ranges = []
    start = prev = numbers[0]
    for number in numbers[1:]:
        if number == prev + 1:
            prev = number
            continue
        ranges.append(f"{start}–{prev}" if start != prev else str(start))
        start = prev = number
    ranges.append(f"{start}–{prev}" if start != prev else str(start))
    return "pages " + ", ".join(ranges)


def issb_span(pages: list[Page]) -> tuple[int, int, str]:
    _chosen, span, label = issb_selection(pages)
    return span[0], span[1], label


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
