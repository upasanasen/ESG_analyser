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
_UNIT = re.compile(r"\b(tco2e|t co2e|co2e|tonnes|tons|mtco2e)\b", re.I)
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

    if item.get("needs_number"):
        page_has_figure = bool(_UNIT.search(page_text) and _NUMBER.search(page_text) and phrase_re_scope(item, page_text))
        if (numbered and _UNIT.search(window)) or page_has_figure:
            row["Status"] = "Disclosed"
            row["Gap note"] = ""
            if page_has_figure and not (numbered and _UNIT.search(window)):
                match = original_phrase_re(phrase).search(page_text)
                if match:
                    row["Quote"] = readable_quote(page_text, match.start(), match.end()) or quote
            return row
        row["Status"] = "Partial"
        row["Gap note"] = (
            f"{item['title']} is mentioned, but a quantified figure with a GHG unit was not found next to the disclosure."
        )
        return row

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


def rows_to_csv_frame(rows: list[dict]):
    import pandas as pd

    columns = ["ID", "Standard", "Paragraph", "Pillar", "Requirement", "Status", "Page", "Quote", "Gap note"]
    return pd.DataFrame(rows, columns=columns)
