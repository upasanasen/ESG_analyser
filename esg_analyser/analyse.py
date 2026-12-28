"""Run the screen. Importing this module registers frameworks and gap checks."""

from __future__ import annotations

import esg_analyser.frameworks  # noqa: F401 — registration
import esg_analyser.gaps  # noqa: F401 — registration
from esg_analyser.brsr import assess_brsr
from esg_analyser.claims import DIRECTIVE_LABEL, find_claims, overall_claim_risk
from esg_analyser.crosswalk import build_crosswalk
from esg_analyser.esrs import assess_esrs
from esg_analyser.ghg import extract_facts
from esg_analyser.ifrs_detect import claims_ifrs
from esg_analyser.ifrs_gap import assess_ifrs, assess_issb
from esg_analyser.languages import detect_language
from esg_analyser.models import Analysis, FrameworkResult, Page
from esg_analyser.registry import FRAMEWORKS, GAP_CHECKS, active_phrases
from esg_analyser.regulations import NOT_SURE, run_regulatory_checks
from esg_analyser.textutil import analysis_span, contains, find_phrase, first_hit

PILLARS: dict[str, tuple[str, ...]] = {
    "Environment": (
        "emissions",
        "renewable energy",
        "water consumption",
        "waste",
        "biodiversity",
        "pollution",
        "circular",
        "climate",
    ),
    "Social": (
        "employees",
        "health and safety",
        "diversity",
        "human rights",
        "training",
        "living wage",
        "community",
    ),
    "Governance": (
        "board",
        "anti-corruption",
        "whistleblowing",
        "remuneration",
        "business conduct",
        "oversight",
    ),
    "Climate": (
        "net zero",
        "transition plan",
        "scenario analysis",
        "physical risk",
        "transition risk",
        "scope 3",
    ),
    "Value chain": (
        "supplier",
        "supply chain",
        "value chain",
        "purchased goods",
        "upstream",
        "downstream",
    ),
}

ESRS_TOPICS: dict[str, tuple[str, ...]] = {
    "ESRS 2 General disclosures": ("esrs 2", "double materiality", "sustainability statement"),
    "ESRS E1 Climate change": ("esrs e1", "scope 1", "scope 2", "transition plan"),
    "ESRS E2 Pollution": ("esrs e2", "pollution", "substances of concern"),
    "ESRS E3 Water": ("esrs e3", "water consumption", "water withdrawal"),
    "ESRS E4 Biodiversity": ("esrs e4", "biodiversity", "ecosystem"),
    "ESRS E5 Resource use": ("esrs e5", "circular", "waste"),
    "ESRS S1 Own workforce": ("esrs s1", "own workforce"),
    "ESRS S2 Value-chain workers": ("esrs s2", "workers in the value chain", "value chain workers"),
    "ESRS S3 Affected communities": ("esrs s3", "affected communities"),
    "ESRS S4 Consumers": ("esrs s4", "consumers and end-users", "end users"),
    "ESRS G1 Business conduct": ("esrs g1", "anti-corruption", "business conduct"),
}


def _coverage(pages: list[Page], phrases: tuple[str, ...], span) -> int:
    if not phrases:
        return 0
    hits = sum(1 for phrase in phrases if contains(pages, phrase, span=span))
    return round(100 * hits / len(phrases))


def _pillars(pages: list[Page], span) -> dict[str, int]:
    return {name: _coverage(pages, phrases, span) for name, phrases in PILLARS.items()}


def _grade(score: int) -> str:
    if score >= 85:
        return "A"
    if score >= 70:
        return "B"
    if score >= 55:
        return "C"
    if score >= 40:
        return "D"
    return "F"


def _band(score: int) -> str:
    if score >= 70:
        return "Broad"
    if score >= 40:
        return "Partial"
    return "Thin"


def _esrs_topics(pages: list[Page], span, claimed: set[str], focus: str) -> list[dict]:
    if "csrd" not in claimed and focus != "European Union":
        return []
    rows = []
    for topic, phrases in ESRS_TOPICS.items():
        score = _coverage(pages, phrases, span)
        if score >= 60:
            status = "Disclosed"
        elif score >= 34:
            status = "Partial"
        else:
            status = "Not found"
        hit = first_hit(pages, phrases, span=span)
        rows.append(
            {
                "ESRS topic": topic,
                "Status": status,
                "Coverage": score,
                "Page": "" if hit is None else str(hit.page),
                "Evidence": "" if hit is None else hit.sentence,
            }
        )
    return rows


def _summary(analysis_bits: dict) -> str:
    names = analysis_bits["names"] or "no named reporting regime"
    assurance = analysis_bits["assurance"]
    assurance_line = f" Assurance language found: {assurance}." if assurance else " No limited or reasonable assurance statement was extracted."
    csrd_line = ""
    if analysis_bits["csrd"]:
        csrd_line = (
            f" Report language: {analysis_bits['language']}. "
            f"ESRS version: {analysis_bits['esrs_version']} "
            f"Material topics named: {analysis_bits['material'] or 'none read from a materiality sentence'}."
        )
    elif analysis_bits["focus"] == "European Union":
        csrd_line = " CSRD/ESRS is not claimed in the document."
    return (
        f"The report names {names}. "
        f"Inside {analysis_bits['span_label']}, disclosure vocabulary covers {analysis_bits['maturity']}/100 "
        f"({analysis_bits['band']})."
        f"{csrd_line} "
        f"{analysis_bits['gap_count']} disclosure gap(s) and {analysis_bits['high_claims']} generic environmental claim(s) without nearby evidence."
        f"{assurance_line} "
        "This is a rule-based screen, not an assurance opinion."
    )


def _recommendations(gaps, claims, frameworks, focus: str) -> list[str]:
    items = [gap.recommendation for gap in gaps[:4]]
    high = [claim for claim in claims if claim.risk == "High"]
    if high:
        items.append(
            "Replace generic environmental adjectives with the measured fact, the boundary and the method. "
            f"{DIRECTIVE_LABEL} is the consumer-law reference for vague claims."
        )
    if focus == "India":
        items.append("Read BRSR Core as nine attributes. A missing attribute is a coverage gap, not a CSRD finding.")
    if focus == "United Arab Emirates":
        items.append("Treat ADX and DFM guidance as voluntary, and IFRS S1/S2 as the reference they point to.")
    if focus == "European Union" and not any(item.framework.id == "csrd" and item.claimed for item in frameworks):
        items.append("The document does not claim CSRD or ESRS. EU readiness items below are preparatory, not a failed filing.")
    items.append("Tie each priority gap to an owner, a year and the page where the evidence will sit.")
    # Preserve order, drop duplicates.
    unique: list[str] = []
    for item in items:
        if item not in unique:
            unique.append(item)
    return unique[:6]


def default_profile() -> dict:
    return {
        "hq": NOT_SURE,
        "employees_1000": NOT_SURE,
        "turnover_450": NOT_SURE,
        "eu_turnover_450": NOT_SURE,
        "eu_subsidiary_200": NOT_SURE,
        "eu_branch_200": NOT_SURE,
        "exports_to_eu": NOT_SURE,
        "cbam_goods": [],
        "cbam_tonnage": NOT_SURE,
        "operates_in_uae": NOT_SURE,
        "listed_in_india": NOT_SURE,
        "india_band": NOT_SURE,
    }


def analyse(pages: list[Page], profile: dict | None = None, focus: str = "Auto-detect") -> Analysis:
    profile = {**default_profile(), **(profile or {})}
    span = analysis_span(pages)
    span_pair = (span[0], span[1])
    span_label = span[2]

    framework_results: list[FrameworkResult] = []
    for framework in FRAMEWORKS:
        hits = []
        claimed = False
        if framework.id in {"ifrs_s1", "ifrs_s2"}:
            found = claims_ifrs(pages, "s1" if framework.id == "ifrs_s1" else "s2")
            if found:
                claimed = True
                hits.append(found)
        else:
            for phrase in active_phrases(framework):
                found = find_phrase(pages, phrase, limit=1, evidence=True) or find_phrase(pages, phrase, limit=1)
                if found:
                    claimed = True
                    hits.extend(found)
                    break
        coverage_phrases = framework.coverage_phrases
        if claimed and framework.lexicon:
            extra = tuple(phrase for group in framework.lexicon.values() for phrase in group)
            coverage_phrases = coverage_phrases + extra
        coverage = _coverage(pages, coverage_phrases, span_pair) if claimed else 0
        framework_results.append(FrameworkResult(framework, claimed, coverage, hits))

    claimed_ids = {item.framework.id for item in framework_results if item.claimed}
    pillars = _pillars(pages, span_pair)
    maturity = round(sum(pillars.values()) / len(pillars)) if pillars else 0
    gaps = [gap for check in GAP_CHECKS if (gap := check(pages, span_pair, claimed_ids, focus))]
    severity_order = {"High": 0, "Medium": 1, "Low": 2}
    gaps.sort(key=lambda gap: severity_order.get(gap.severity, 9))
    claims = find_claims(pages)
    in_section = extract_facts(pages, span_pair)
    anywhere = extract_facts(pages, None)
    scope_facts = [fact for fact in in_section if fact.kind.startswith("scope_")] or [
        fact for fact in anywhere if fact.kind.startswith("scope_")
    ]
    other_facts = [fact for fact in anywhere if not fact.kind.startswith("scope_")]
    facts = scope_facts + other_facts
    brsr = assess_brsr(pages)
    regulations = run_regulatory_checks(profile, pages, focus)
    esrs_claimed = "csrd" in claimed_ids or focus == "European Union"
    esrs_topics, datapoints, esrs_version, materials = assess_esrs(pages, span_pair, esrs_claimed and "csrd" in claimed_ids)
    if focus == "European Union" and "csrd" not in claimed_ids:
        esrs_version = "CSRD/ESRS is not claimed. EU focus does not invent an ESRS score."
    language = detect_language(pages)
    assurance = ", ".join(fact.value for fact in facts if fact.kind == "assurance")
    names = ", ".join(item.framework.name for item in framework_results if item.claimed) or ""
    high_claims = sum(1 for claim in claims if claim.risk == "High")
    summary = _summary(
        {
            "names": names,
            "span_label": span_label,
            "maturity": maturity,
            "band": _band(maturity),
            "csrd": "csrd" in claimed_ids,
            "esrs_version": esrs_version,
            "material": ", ".join(row["Topic"] for row in materials if row["Reading"] != "not material"),
            "language": language,
            "focus": focus,
            "gap_count": len(gaps),
            "high_claims": high_claims,
            "assurance": assurance,
        }
    )
    ifrs_rows, ifrs_summary = assess_ifrs(pages, span_pair)
    result = Analysis(
        page_count=len(pages),
        char_count=sum(len(page.text) for page in pages),
        span=span_pair,
        span_label=span_label,
        frameworks=framework_results,
        pillars=pillars,
        maturity=maturity,
        grade=_grade(maturity),
        band=_band(maturity),
        esrs_topics=esrs_topics,
        esrs_version=esrs_version,
        material_topics=materials,
        datapoints=datapoints,
        crosswalk=[],
        language=language,
        gaps=gaps,
        claims=claims,
        claim_risk=overall_claim_risk(claims),
        facts=facts,
        brsr=brsr,
        regulations=regulations,
        summary=summary,
        recommendations=_recommendations(gaps, claims, framework_results, focus),
        focus=focus,
        ifrs_gap=ifrs_rows,
        ifrs_summary=ifrs_summary,
    )
    result.crosswalk = build_crosswalk(result)
    return result


def analyse_issb(pages: list[Page]) -> dict:
    """Run only the IFRS S1/S2 gap assessment, including on annual reports."""

    rows, summary, span, span_label = assess_issb(pages)
    return {
        "page_count": len(pages),
        "span": span,
        "span_label": span_label,
        "ifrs_gap": rows,
        "ifrs_summary": summary,
    }
