"""Registries. Add a framework, gap check or claim rule by appending here.

ESG-5 can append to ``TOPIC_CHECKS`` or ``GAP_CHECKS``.
ESG-8 can fill ``Framework.lexicon`` and the matcher will pick the phrases up
once ``framework_phrases`` is taught to read them (see ``active_phrases``).
ESG-10 can group frameworks that share ``crosswalk_ids``.
"""

from __future__ import annotations

from collections.abc import Callable

from esg_analyser.models import Framework, Gap, Page

FRAMEWORKS: list[Framework] = []
GAP_CHECKS: list[Callable[[list[Page], tuple[int, int], set[str], str], Gap | None]] = []


def register_framework(framework: Framework) -> Framework:
    FRAMEWORKS.append(framework)
    return framework


def register_gap(fn):
    GAP_CHECKS.append(fn)
    return fn


def active_phrases(framework: Framework) -> tuple[str, ...]:
    """Claim phrases plus any lexicon entries registered for later languages."""

    extra: list[str] = []
    for phrases in framework.lexicon.values():
        extra.extend(phrases)
    return framework.phrases + tuple(extra)


def frameworks_for(jurisdiction: str | None = None) -> list[Framework]:
    if not jurisdiction or jurisdiction == "Auto-detect":
        return list(FRAMEWORKS)
    return [item for item in FRAMEWORKS if item.jurisdiction in {jurisdiction, "Global"}]
