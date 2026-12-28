"""Shared result types. Plugins should return these rather than new dict shapes."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Page:
    number: int
    text: str
    norm: str


@dataclass(frozen=True)
class Hit:
    phrase: str
    page: int
    sentence: str


@dataclass(frozen=True)
class Framework:
    """One disclosure regime or voluntary guide.

    ``phrases`` decide whether the report claims the regime.
    ``coverage_phrases`` are the word-boundary checks behind a coverage score.
    ``lexicon`` is reserved for ESG-8 (language code -> extra phrases).
    ``crosswalk_ids`` is reserved for ESG-10.
    ``datapoint_ids`` is reserved for ESG-5.
    """

    id: str
    name: str
    jurisdiction: str
    binding: str
    description: str
    phrases: tuple[str, ...]
    coverage_phrases: tuple[str, ...]
    source_label: str
    source_url: str
    lexicon: dict[str, tuple[str, ...]] = field(default_factory=dict)
    crosswalk_ids: tuple[str, ...] = ()
    datapoint_ids: tuple[str, ...] = ()


@dataclass
class FrameworkResult:
    framework: Framework
    claimed: bool
    coverage: int
    hits: list[Hit] = field(default_factory=list)


@dataclass
class Gap:
    id: str
    severity: str
    title: str
    recommendation: str
    regime: str
    page: int | None = None
    sentence: str = ""


@dataclass
class Claim:
    risk: str
    claim_type: str
    phrase: str
    page: int
    sentence: str
    reason: str


@dataclass
class Fact:
    kind: str
    label: str
    value: str
    page: int
    sentence: str


@dataclass
class CoreKpi:
    attribute: str
    status: str
    page: int | None
    sentence: str
    value: str


@dataclass
class BrsrResult:
    detected: bool
    sections: dict[str, bool]
    principles: dict[str, bool]
    core: list[CoreKpi]
    value_chain_mentioned: bool
    coverage: int


@dataclass
class RegResult:
    key: str
    name: str
    plain: str
    status: str
    why: str
    actions: list[str]
    key_facts: list[str]
    evidence_found: list[str]
    evidence_quotes: list[Hit]
    sources: list[tuple[str, str]]
    jurisdiction: str


@dataclass
class Analysis:
    page_count: int
    char_count: int
    span: tuple[int, int]
    span_label: str
    frameworks: list[FrameworkResult]
    pillars: dict[str, int]
    maturity: int
    grade: str
    band: str
    esrs_topics: list[dict]
    esrs_version: str
    material_topics: list[dict]
    datapoints: list[dict]
    crosswalk: list[dict]
    language: str
    gaps: list[Gap]
    claims: list[Claim]
    claim_risk: str
    facts: list[Fact]
    brsr: BrsrResult
    regulations: list[RegResult]
    summary: str
    recommendations: list[str]
    focus: str
    ifrs_gap: list[dict] = field(default_factory=list)
    ifrs_summary: list[dict] = field(default_factory=list)

    @property
    def claimed(self) -> list[FrameworkResult]:
        return [f for f in self.frameworks if f.claimed]
