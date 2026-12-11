"""One row per finding, with ESRS, IFRS S1/S2, GRI and BRSR columns.

Equivalence is stated only where a standard-setter has said so.
BRSR overlap is thematic. SEBI has not published an equivalence with ESRS or IFRS.
"""

from __future__ import annotations

from esg_analyser.models import Analysis

GHG_EQUIVALENCE = (
    "GRI 102 and IFRS S2: Scope 1, 2 and 3 GHG disclosures are treated as equivalent "
    "when measured with the GHG Protocol Corporate Standard (2004). "
    "IFRS Foundation, 26 June 2025."
)
GHG_URL = "https://www.ifrs.org/news-and-events/news/2025/06/gri-102-ifrs-s2-reporting-and-equivalence/"
CLIMATE_ALIGNMENT = (
    "The IFRS Foundation describes a high degree of alignment between ISSB climate disclosures "
    "and ESRS climate disclosures. That is not a paragraph-by-paragraph equivalence for this datapoint."
)
BRSR_NOTE = "Thematic overlap only. SEBI has not stated equivalence with ESRS or IFRS."


def _row(finding: str, page: str, sentence: str, esrs: str, ifrs: str, gri: str, brsr: str, equivalence: str) -> dict:
    return {
        "Finding": finding,
        "Page": page,
        "Sentence": sentence,
        "ESRS": esrs,
        "IFRS S1/S2": ifrs,
        "GRI": gri,
        "BRSR": brsr,
        "Equivalence": equivalence,
    }


def build_crosswalk(analysis: Analysis) -> list[dict]:
    rows: list[dict] = []
    for item in analysis.datapoints:
        ifrs = ""
        gri = ""
        brsr = ""
        note = ""
        if item["Datapoint"] == "E1-8":
            ifrs = "IFRS S2 greenhouse gas emissions (Scope 1, 2 and 3)"
            gri = "GRI 102 GHG emissions"
            brsr = "BRSR Core — greenhouse gas footprint"
            note = f"{GHG_EQUIVALENCE} {GHG_URL}"
        elif item["Datapoint"] in {"E1-1", "E1-2", "E1-6"}:
            ifrs = "IFRS S2 strategy, risks and targets"
            note = CLIMATE_ALIGNMENT
        elif item["Standard"] == "ESRS 2":
            ifrs = "IFRS S1 general requirements (governance, strategy, risk management)"
            note = "Partial overlap with IFRS S1. Not a stated equivalence of each ESRS 2 disclosure requirement."
        if item["Status"] in {"not addressed", "not material", "phase-in omitted"} and not item["Evidence"]:
            continue
        rows.append(
            _row(
                f"{item['Datapoint']} {item['Disclosure']}",
                item["Page"],
                item["Evidence"],
                f"{item['Standard']} {item['Datapoint']} — {item['Status']}",
                ifrs,
                gri,
                brsr,
                note,
            )
        )
    for topic in analysis.material_topics:
        rows.append(
            _row(
                f"Materiality: {topic['Topic']}",
                topic.get("Page", ""),
                topic.get("Sentence", ""),
                f"ESRS double materiality — {topic['Reading']}",
                "IFRS S1 material sustainability-related risks and opportunities" if topic["Topic"] != "Biodiversity" else "",
                "",
                "",
                "ESRS double materiality is wider than IFRS S1 investor materiality: impacts that are not financially material still belong in the ESRS statement.",
            )
        )
    for fact in analysis.facts:
        if not fact.kind.startswith("scope_"):
            continue
        rows.append(
            _row(
                f"{fact.label} figure",
                str(fact.page),
                fact.sentence,
                "ESRS E1-8",
                "IFRS S2 GHG emissions",
                "GRI 102",
                "BRSR Core greenhouse gas footprint",
                f"{GHG_EQUIVALENCE} {GHG_URL}",
            )
        )
    if analysis.brsr.detected:
        for core in analysis.brsr.core:
            if core.status == "Not found":
                continue
            rows.append(
                _row(
                    f"BRSR Core — {core.attribute}",
                    "" if not core.page else str(core.page),
                    core.sentence,
                    "",
                    "IFRS S2 climate" if "greenhouse" in core.attribute.lower() else "",
                    "GRI topic disclosure" if core.attribute.lower().startswith("greenhouse") else "",
                    f"{core.attribute} — {core.status}",
                    BRSR_NOTE,
                )
            )
    return rows
