"""Requirement-by-requirement IFRS S1/S2 gap assessment.

The checklist lives in ``data/ifrs_s1_s2_checklist.json``. Status is
conservative: no evidence is Missing, and a bare keyword without
substantive content is Partial at most. Contents and index pages are
not evidence.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from esg_analyser.models import Page
from esg_analyser.textutil import evidence_pages, normalize, original_phrase_re, readable_quote

CHECKLIST_PATH = Path(__file__).resolve().parent / "data" / "ifrs_s1_s2_checklist.json"
_NUMBER = re.compile(
    r"(?<![,\d])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*"
    r"(million|mn|billion|bn|thousand|kt|mt|tonnes|tons|t|%|percent)?",
    re.I,
)
_UNIT = re.compile(r"\b(tco2e|t co2e|co2e|tonnes|tons|mtco2e|mt co2e)\b", re.I)
_GHG_NUM = r"(?<![,\d])(\d{1,3}(?:[ ,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)"
_GHG_UNIT = (
    r"(?:t\s*co2-?eq?|tco2-?eq?|mt\s*co2-?e|mtco2e|"
    r"(?:metric\s+)?(?:tonnes?|tons?)(?:\s+of)?\s+co2-?e|co2-?eq)"
)
_GHG_FIGURE = re.compile(
    rf"{_GHG_NUM}\s*(million|mn|billion|bn|thousand|kt|mt)?\s*{_GHG_UNIT}",
    re.I,
)
_GHG_FIGURE_AFTER_UNIT = re.compile(
    rf"{_GHG_UNIT}\)?\s*[:\-]?\s*{_GHG_NUM}",
    re.I,
)
_PERCENT = re.compile(r"\b\d+(?:\.\d+)?\s*(?:%|percent)\b", re.I)
_MONEY = re.compile(
    r"\b(?:aed|usd|eur|gbp)\s*\d|\b\d+(?:\.\d+)?\s*(?:million|billion|mn|bn)\b",
    re.I,
)
_PRICE = re.compile(
    r"(?:(?:usd|aed|eur|\$)\s*\d+(?:\.\d+)?)|(?:\d+(?:\.\d+)?\s*(?:usd|aed|eur|/t|/tco2e|per tonne|per tco2e))",
    re.I,
)
_FINANCED_METHOD = re.compile(
    r"\b(pcaf(?:'s)? classification|partnership for carbon accounting financials standard|"
    r"financed emissions methodology|measured (?:using|under|with) pcaf|pcaf standard)\b",
    re.I,
)
_FINANCED_SPLIT = re.compile(
    r"\b(asset class(?:es)?|by sector|per sector|sector(?:al)? breakdown|business loans|project finance)\b",
    re.I,
)
_FINANCED_COVER = re.compile(
    r"\b(coverage|portfolio coverage|\d+(?:\.\d+)?\s*% of (?:the )?(?:portfolio|exposure|financed emissions|corporate))\b",
    re.I,
)
_GOVERNANCE_ONLY = re.compile(
    r"\b(reviewed and approved|committee|framework and guidelines|meeting highlights)\b",
    re.I,
)
_FI = re.compile(
    r"\b(commercial bank|investment bank|asset management|financed emissions|"
    r"lending portfolio|islamic bank|wholesale bank|retail bank|insurer|insurance)\b",
    re.I,
)
_PILLARS = (
    "General requirements",
    "Governance",
    "Strategy",
    "Risk management",
    "Metrics and targets",
)


@lru_cache(maxsize=1)
def load_checklist() -> dict:
    with CHECKLIST_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def requirements() -> list[dict]:
    return list(load_checklist()["requirements"])


def _is_financial_institution(pages: list[Page]) -> bool:
    hits = 0
    for page in pages:
        if _FI.search(page.norm):
            hits += 1
            if hits >= 2:
                return True
    blob = " ".join(page.norm[:400] for page in pages[:4])
    return bool(re.search(r"\b(bank|pjsc|insurance)\b", blob))


def _best_hit(pages: list[Page], phrases: tuple[str, ...], substance: tuple[str, ...] = (), needs_number: bool = False) -> tuple[Page, str, str] | None:
    compiled = [(phrase, original_phrase_re(phrase)) for phrase in phrases if phrase.strip()]
    best: tuple[int, Page, str, str] | None = None
    for page in pages:
        text = page.text or ""
        for phrase, rx in compiled:
            match = rx.search(text)
            if not match:
                continue
            quote = readable_quote(text, match.start(), match.end())
            cues = _substance_count(quote, substance, phrase)
            score = len(quote) + 40 * cues
            if re.search(r"\b(is|are|was|were|has|have|the group|we )\b", quote, re.I):
                score += 80
            if needs_number and _has_number(quote) and _UNIT.search(quote + " " + text):
                score += 200
            if best is None or score > best[0]:
                best = (score, page, phrase, quote)
            break
    if best is None:
        return None
    return best[1], best[2], best[3]


_SCOPE_NOT_OWN = re.compile(
    r"counterpart|investee|clients?'|financed emission|as a share|intensity|"
    r"of which scope|carbon-related|"
    r"kg co2e\s*/|tco2e\s*/|covers? scope|target is to reduce|reduction targets?",
    re.I,
)


def _scope_figure_page(item: dict, pages: list[Page]) -> tuple[Page, str] | None:
    """Find an absolute Scope figure for the reporting entity.

    A counterparty, financed-emissions or intensity mention is not the
    entity's own Scope 1, Scope 2 or Scope 3 total.
    """

    mentions = [phrase for phrase in item.get("mention") or () if phrase.strip()]
    best: tuple[int, Page, str] | None = None
    for candidate in pages:
        text = candidate.text or ""
        for phrase in mentions:
            match = original_phrase_re(phrase).search(text)
            if not match:
                continue
            window = text[max(0, match.start() - 180) : match.end() + 480]
            if _SCOPE_NOT_OWN.search(window) or not _has_ghg_figure(window):
                continue
            score = 2
            if re.search(r"\bgross scope\b", window, re.I):
                score += 3
            if best is None or score > best[0]:
                best = (score, candidate, readable_quote(text, match.start(), match.end()))
    if best is None:
        return None
    return best[1], best[2]


def _has_ghg_figure(text: str) -> bool:
    """True when a GHG quantity is written before or after the unit.

    European reports use tCO2eq, space thousands separators, and table
    headers that put the unit above or before the figure.
    """

    blob = text or ""
    if _GHG_FIGURE.search(blob) or _GHG_FIGURE_AFTER_UNIT.search(blob):
        return True
    for unit in re.finditer(_GHG_UNIT, blob, re.I):
        window = blob[max(0, unit.start() - 80) : unit.end() + 80]
        for match in re.finditer(r"(?<![\d.,])(\d{1,3}(?:[ ,]\d{3})+|\d{2,})(?!\s*%)", window):
            raw = match.group(1).replace(" ", "").replace(",", "")
            if not raw.isdigit():
                continue
            value = int(raw)
            if 1990 <= value <= 2035:
                continue
            if value >= 10:
                return True
    return False


def phrase_re_scope(item: dict, text: str) -> bool:
    lowered = normalize(text)
    return any(token.strip() and token.strip() in lowered for token in item.get("mention") or ())


def _has_number(text: str) -> bool:
    return bool(_NUMBER.search(text) and (_UNIT.search(text) or re.search(r"\d", text)))


def _substance_count(text: str, cues: tuple[str, ...], mention_phrase: str = "") -> int:
    lowered = normalize(text)
    mention_n = normalize(mention_phrase)
    count = 0
    for cue in cues:
        token = cue.strip()
        if not token:
            continue
        # The mention itself is not substance. "scenario analysis" does not
        # become Disclosed just because it contains the word "scenario".
        if mention_n and token in mention_n:
            continue
        if token in lowered:
            count += 1
    return count


def _status_for(item: dict, pages: list[Page], fi: bool) -> dict:
    mention = tuple(item.get("mention") or ())
    substance = tuple(item.get("substance") or ())
    hit = _best_hit(pages, mention, substance, bool(item.get("needs_number")))
    row = {
        "ID": item["id"],
        "Standard": item["standard"],
        "Paragraph": item["paragraph"],
        "Pillar": item["pillar"],
        "Requirement": item["title"],
        "Status": "Missing",
        "Page": "",
        "Quote": "",
        "Gap note": "",
    }
    if item.get("financial_institution") and not fi:
        row["Gap note"] = (
            "No financed-emissions disclosure found. IFRS S2 paragraph 29(a)(vi)(2) "
            "requires this when activities include asset management, commercial banking or insurance."
        )
        if hit is None:
            return row
    if hit is None:
        row["Gap note"] = f"No disclosure found for {item['title']} ({item['standard']} paragraph {item['paragraph']})."
        return row

    page, phrase, quote = hit
    window = quote or page.text
    # A nearby window can supply substance; the whole page cannot, or a heading
    # on a long page would be scored as Disclosed.
    page_text = page.text or ""
    cues = _substance_count(window, substance, phrase)
    numbered = _has_number(window)
    heading_only = len(normalize(quote)) < 56
    row["Page"] = str(page.number)
    row["Quote"] = quote

    metric = item.get("metric") or ("ghg_scope" if item.get("needs_number") else "")
    if metric:
        return _score_metric(item, metric, pages, row, page, phrase, quote)

    if heading_only or cues < 1:

        row["Status"] = "Partial"
        row["Gap note"] = (
            f"The report mentions {phrase}, but the surrounding text does not cover the substance of "
            f"{item['standard']} paragraph {item['paragraph']}."
        )
        return row

    row["Status"] = "Disclosed"
    row["Gap note"] = ""
    return row


def _page_blob(pages: list[Page], page: Page) -> str:
    nearby = [item.text or "" for item in pages if abs(item.number - page.number) <= 1]
    return "\n".join(nearby) if nearby else (page.text or "")


def _score_metric(item: dict, metric: str, pages: list[Page], row: dict, page: Page, phrase: str, quote: str) -> dict:
    blob = _page_blob(pages, page)
    window = f"{quote}\n{blob}"
    if metric == "financed_emissions":
        return _score_financed(item, pages, row, page, quote)
    if metric == "ghg_scope":
        figure_page = _scope_figure_page(item, pages)
        if figure_page is not None:
            candidate, cand_quote = figure_page
            row["Page"] = str(candidate.number)
            row["Quote"] = cand_quote
            row["Status"] = "Disclosed"
            row["Gap note"] = ""
            return row
        row["Status"] = "Partial"
        row["Gap note"] = (
            f"{item['title']} is mentioned, but a quantified figure with a GHG unit was not found next to the disclosure."
        )
        return row
    if metric == "exposure":
        quantified = bool(_PERCENT.search(window) or _MONEY.search(window) or _GHG_FIGURE.search(window))
        if quantified and re.search(r"\b(asset|portfolio|exposure|lending|investment|percent|%)\b", window, re.I):
            row["Status"] = "Disclosed"
            row["Gap note"] = ""
            return row
        row["Status"] = "Partial"
        row["Gap note"] = (
            f"{item['title']} is mentioned, but the amount or percentage of assets or activities was not found."
        )
        return row
    if metric == "capital":
        if _MONEY.search(window):
            row["Status"] = "Disclosed"
            row["Gap note"] = ""
            return row
        row["Status"] = "Partial"
        row["Gap note"] = f"{item['title']} is mentioned, but no amount of capital deployed was found."
        return row
    if metric == "carbon_price":
        if _PRICE.search(window) or re.search(r"\b\d+(?:\.\d+)?\s*(?:usd|aed|eur)?\s*(?:per|/)\s*t", window, re.I):
            row["Status"] = "Disclosed"
            row["Gap note"] = ""
            return row
        row["Status"] = "Partial"
        row["Gap note"] = (
            f"{item['title']} is mentioned, but the price per metric tonne used in decision-making was not found."
        )
        return row
    row["Status"] = "Partial"
    row["Gap note"] = f"The report mentions {phrase}, but the metric disclosure is incomplete."
    return row


def _score_financed(item: dict, pages: list[Page], row: dict, page: Page, quote: str) -> dict:
    """Disclosed only when financed emissions are actually reported.

    A committee reviewing a financed-emissions framework is governance
    context, not the IFRS S2 Category 15 disclosure.
    """

    best = None
    chapter = "\n".join(candidate.text or "" for candidate in pages)
    # A CSRD financed-emissions note often splits the figure, PCAF method,
    # asset-class table and coverage across neighbouring pages.
    chapter_figure = _has_ghg_figure(chapter)
    chapter_method = bool(
        _FINANCED_METHOD.search(chapter)
        or (re.search(r"\bpcaf\b", chapter, re.I) and re.search(r"\b(asset class|methodology|measured|classification|data quality)\b", chapter, re.I))
    )
    chapter_split = bool(_FINANCED_SPLIT.search(chapter))
    chapter_cover = bool(_FINANCED_COVER.search(chapter) or re.search(r"\b\d+(?:\.\d+)?\s*% of (?:the )?(?:group'?s )?(?:balance sheet|lending|loans|portfolio|exposure)\b", chapter, re.I))
    for candidate in pages:
        text = candidate.text or ""
        match = re.search(r"financed emissions|facilitated emissions|category 15", text, re.I)
        if not match:
            continue
        # Score the passage around the financed-emissions mention, not every
        # Scope figure that happens to sit on the same page.
        left = max(0, match.start() - 900)
        right = min(len(text), match.end() + 1400)
        blob = text[left:right]
        figure = bool(_has_ghg_figure(blob) or _has_ghg_figure(text))
        method = bool(_FINANCED_METHOD.search(blob) or re.search(r"\bpcaf\b", blob, re.I) and re.search(r"\b(asset class|methodology|measured|classification)\b", blob, re.I))
        split = bool(_FINANCED_SPLIT.search(blob))
        cover = bool(_FINANCED_COVER.search(blob))
        score = 10 * figure + 4 * method + 3 * split + 2 * cover
        if _GOVERNANCE_ONLY.search(blob) and not figure:
            score -= 3
        cand_quote = readable_quote(text, match.start(), match.end())
        packed = (score, figure, method, split, cover, candidate, cand_quote)
        if best is None or packed[0] > best[0]:
            best = packed
    if best is None:
        row["Status"] = "Partial"
        row["Gap note"] = (
            "Financed emissions are mentioned, but absolute figures, methodology, asset-class or sector split, and coverage were not found."
        )
        return row
    _score, figure, method, split, cover, candidate, cand_quote = best
    figure = figure or chapter_figure
    method = method or chapter_method
    split = split or chapter_split
    cover = cover or chapter_cover
    row["Page"] = str(candidate.number)
    row["Quote"] = cand_quote
    if figure and method and split and cover:
        row["Status"] = "Disclosed"
        row["Gap note"] = ""
        return row
    missing = []
    if not figure:
        missing.append("absolute financed-emissions figures in tCO2e")
    if not split:
        missing.append("an asset-class or sector breakdown")
    if not method:
        missing.append("the methodology, such as PCAF")
    if not cover:
        missing.append("portfolio coverage")
    row["Status"] = "Partial"
    row["Gap note"] = (
        "Financed emissions are mentioned, but the disclosure does not yet show "
        + ", ".join(missing)
        + "."
    )
    return row


def summarise(rows: list[dict]) -> list[dict]:
    summary = []
    for pillar in _PILLARS:
        group = [row for row in rows if row["Pillar"] == pillar]
        if not group:
            continue
        summary.append(
            {
                "Pillar": pillar,
                "Disclosed": sum(1 for row in group if row["Status"] == "Disclosed"),
                "Partial": sum(1 for row in group if row["Status"] == "Partial"),
                "Missing": sum(1 for row in group if row["Status"] == "Missing"),
                "Requirements": len(group),
            }
        )
    return summary


def assess_ifrs(pages: list[Page], span: tuple[int, int] | None = None) -> tuple[list[dict], list[dict]]:
    pool = evidence_pages(pages, span)
    fi = _is_financial_institution(pages)
    rows = [_status_for(item, pool, fi) for item in requirements()]
    return rows, summarise(rows)


def assess_issb(pages: list[Page]) -> tuple[list[dict], list[dict], tuple[int, int], str]:
    """ISSB screen for sustainability reports, annual reports and financial reports."""

    from esg_analyser.textutil import issb_selection

    chosen, span, label = issb_selection(pages)
    rows, summary = assess_ifrs(chosen or pages, None)
    return rows, summary, span, label


def rows_to_csv_frame(rows: list[dict]):
    import pandas as pd

    columns = ["ID", "Standard", "Paragraph", "Pillar", "Requirement", "Status", "Page", "Quote", "Gap note"]
    return pd.DataFrame(rows, columns=columns)
