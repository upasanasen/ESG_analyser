"""Disclosure gaps with negation and future-tense guards.

A phrase that only appears as 'we will conduct…' does not close a gap.
Severity follows the regime the report actually claims, unless the user
has focused a jurisdiction.
"""

from __future__ import annotations

import re

from esg_analyser.models import Gap, Page
from esg_analyser.registry import register_gap
from esg_analyser.textutil import contains, pages_in, sentences

_DONE = re.compile(
    r"\b(conducted|completed|performed|undertook|carried out|was completed|has been conducted|undertook)\b"
)
_FUTURE = re.compile(
    r"\b(will|plan to|plans to|intend to|intends to|aim to|aims to|going to|next year)\b"
)
_NEGATION = re.compile(
    r"\b(not yet|do not have|does not have|have not|has not|no transition plan|without a transition plan|not conducted|not completed)\b"
)
_BOARD = re.compile(
    r"(?<![a-z0-9])board\b.{0,220}\b(?:oversight|oversees|oversee)\b"
    r"|\b(?:oversight|oversees|oversee)\b.{0,160}\bboard\b"
)


def _blocked(sentence: str) -> bool:
    if _DONE.search(sentence):
        return False
    return bool(_FUTURE.search(sentence) or _NEGATION.search(sentence))


def _matching_sentence(pages: list[Page], span, pattern: re.Pattern[str]) -> str | None:
    found_blocked = None
    for page in pages_in(pages, span):
        for sentence in sentences(page):
            if pattern.search(sentence):
                if _blocked(sentence):
                    found_blocked = sentence
                    continue
                return sentence
    return None if found_blocked is None else ""


def _open_sentence(pages, span, pattern: re.Pattern[str]) -> tuple[bool, str]:
    """Return (closed, example sentence). Empty example means only a blocked hit."""

    blocked = ""
    for page in pages_in(pages, span):
        for sentence in sentences(page):
            if not pattern.search(sentence):
                continue
            if _blocked(sentence):
                blocked = sentence
                continue
            return True, sentence
    return False, blocked


@register_gap
def gap_board(pages, span, claimed: set[str], focus: str) -> Gap | None:
    closed, sentence = _open_sentence(pages, span, _BOARD)
    if closed:
        return None
    talks = contains(pages, "board", span=span) and (
        contains(pages, "sustainability", span=span) or "csrd" in claimed or "brsr" in claimed
    )
    if not talks:
        return None
    return Gap(
        id="board_oversight",
        severity="Medium",
        title="Board oversight of sustainability is not described",
        recommendation="State which board or committee oversees sustainability, in a sentence that links the board to that oversight.",
        regime="Any report",
        sentence=sentence,
    )


@register_gap
def gap_double_materiality(pages, span, claimed: set[str], focus: str) -> Gap | None:
    relevant = "csrd" in claimed or focus == "European Union"
    if not relevant:
        return None
    closed, sentence = _open_sentence(pages, span, re.compile(r"\bdouble materiality\b"))
    if closed:
        return None
    planned = bool(sentence)
    severity = "High" if "csrd" in claimed else "Medium"
    title = (
        "Double materiality is described as planned, not as done"
        if planned
        else "Double materiality assessment not described"
    )
    return Gap(
        id="double_materiality",
        severity=severity,
        title=title,
        recommendation="Describe the impact and financial materiality process, who was involved, and the topics it produced. A plan to do it later does not close this.",
        regime="CSRD / ESRS",
        sentence=sentence,
    )


@register_gap
def gap_scope3(pages, span, claimed: set[str], focus: str) -> Gap | None:
    has_12 = contains(pages, "scope 1", span=span) or contains(pages, "scope 2", span=span)
    if not has_12:
        return None
    if contains(pages, "scope 3", span=span):
        return None
    return Gap(
        id="scope_3",
        severity="Medium",
        title="Scope 1 or 2 is disclosed without Scope 3",
        recommendation="Disclose material Scope 3 categories, or state why Scope 3 is not material, with the boundary and method.",
        regime="Climate",
    )


@register_gap
def gap_transition(pages, span, claimed: set[str], focus: str) -> Gap | None:
    climate = bool(claimed & {"csrd", "ifrs_s2", "ghg"}) or contains(pages, "net zero", span=span)
    if not climate:
        return None
    closed, sentence = _open_sentence(pages, span, re.compile(r"\btransition plan\b"))
    if closed:
        return None
    return Gap(
        id="transition_plan",
        severity="Medium" if "csrd" in claimed or "ifrs_s2" in claimed else "Low",
        title="No climate transition plan is described" if not sentence else "Transition plan is only described as future work",
        recommendation="Explain the actions, spending and owners that connect the climate target to the business plan.",
        regime="Climate",
        sentence=sentence,
    )


_INTERIM = re.compile(
    r"\b(target|reduction|reduce|interim|near-term)\b.{0,80}\b20(2[5-9]|3[0-5])\b"
    r"|\b20(2[5-9]|3[0-5])\b.{0,80}\b(target|reduction|reduce|interim|near-term)\b"
)
_VISION_ONLY = re.compile(r"\b(vision 2030|agenda 2030|uae vision)\b")
_CLIMATE_WORD = re.compile(r"\b(scope|emission|ghg|net zero|climate)\b")


@register_gap
def gap_interim(pages, span, claimed: set[str], focus: str) -> Gap | None:
    if not contains(pages, "net zero", span=span):
        return None
    for page in pages_in(pages, span):
        for sentence in sentences(page):
            if not _INTERIM.search(sentence) or not _CLIMATE_WORD.search(sentence):
                continue
            if _VISION_ONLY.search(sentence) and not re.search(r"\b(target|reduction|reduce|interim)\b", sentence):
                continue
            if _blocked(sentence):
                continue
            return None
    return Gap(
        id="interim_target",
        severity="Medium",
        title="No near-term climate target is described",
        recommendation="Add a target year between 2025 and 2035 tied to emissions, not only a 2050 net-zero line or a national vision date.",
        regime="Climate",
    )


@register_gap
def gap_human_rights(pages, span, claimed: set[str], focus: str) -> Gap | None:
    if not ({"csrd", "brsr"} & claimed):
        return None
    if not contains(pages, "human rights", span=span):
        return Gap(
            id="human_rights",
            severity="Medium",
            title="Human rights are not discussed",
            recommendation="Describe salient human-rights risks, due diligence, and how issues are remediated.",
            regime="CSRD / BRSR",
        )
    process = re.compile(r"\b(due diligence|salient|grievance|remediation|remedial)\b")
    for page in pages_in(pages, span):
        for sentence in sentences(page):
            if "human rights" in sentence and process.search(sentence):
                return None
    return Gap(
        id="human_rights",
        severity="Low",
        title="Human rights are named without a due-diligence process",
        recommendation="Add the process: salient risks, findings, grievance channels, and remediation.",
        regime="CSRD / BRSR",
    )


@register_gap
def gap_biodiversity(pages, span, claimed: set[str], focus: str) -> Gap | None:
    if "csrd" not in claimed and "tnfd" not in claimed:
        return None
    if contains(pages, "biodiversity", span=span) or contains(pages, "ecosystem", span=span):
        return None
    return Gap(
        id="biodiversity",
        severity="Low",
        title="Biodiversity is not addressed in a report that claims ESRS or TNFD",
        recommendation="If biodiversity is not material, say so. If it is, disclose locations, impacts and actions.",
        regime="ESRS / TNFD",
    )
