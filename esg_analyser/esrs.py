"""Revised ESRS screen for Delegated Regulation (EU) 2026/1563.

Datapoint depth is ESRS 2 and E1. Other topical standards stay at topic
level. XBRL tagging is labelled draft: EFRAG's 2026 taxonomy was a
consultation draft and ESMA has not made tagging mandatory.

Statuses: evidenced, thin, not material, phase-in omitted, not addressed.
"""

from __future__ import annotations

import re

from esg_analyser.languages import TERMS, phrases
from esg_analyser.models import Page
from esg_analyser.textutil import evidence_pages, find_phrase, first_hit, pages_in, phrase_re, sentences

EURLEX_2026 = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026R1563"
EURLEX_2023 = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R2772"
XBRL_NOTE = (
    "Draft. EFRAG's 2026 draft XBRL taxonomy is not a tagging rule. "
    "Digital tagging is not mandatory until ESMA and the Commission adopt it under the ESEF regime."
)
XBRL_URL = (
    "https://www.efrag.org/en/news-and-calendar/news/"
    "efrag-releases-draft-esrs-xbrl-taxonomy-for-the-revised-esrs-and-launches-public-consultation"
)

# id, standard, name, concepts used as evidence, phase-in eligible
DATAPOINTS: tuple[tuple[str, str, str, tuple[str, ...], bool], ...] = (
    ("BP-1", "ESRS 2", "Basis for preparation of the sustainability statement", ("sustainability_statement", "esrs_2"), False),
    ("BP-2", "ESRS 2", "Specific information if phasing-in options are used", ("esrs_2",), False),
    ("GOV-1", "ESRS 2", "Role of the administrative, management and supervisory bodies", ("esrs_2",), False),
    ("GOV-2", "ESRS 2", "Sustainability-related performance in incentive schemes", ("esrs_2",), False),
    ("GOV-3", "ESRS 2", "Statement on due diligence", ("esrs_2",), False),
    ("GOV-4", "ESRS 2", "Risk management and internal controls over sustainability reporting", ("esrs_2",), False),
    ("SBM-1", "ESRS 2", "Strategy, business model and value chain", ("esrs_2",), False),
    ("SBM-2", "ESRS 2", "Interests and views of stakeholders", ("esrs_2",), False),
    ("SBM-3", "ESRS 2", "Material impacts, risks and opportunities and strategy", ("double_materiality", "esrs_2"), False),
    ("IRO-1", "ESRS 2", "Process to identify and assess material impacts, risks and opportunities", ("double_materiality",), False),
    ("IRO-2", "ESRS 2", "Material impacts, risks and opportunities included in the statement", ("double_materiality",), False),
    ("GDR-P", "ESRS 2", "Policies", ("esrs_2",), False),
    ("GDR-A", "ESRS 2", "Actions and resources", ("esrs_2",), False),
    ("GDR-M", "ESRS 2", "Metrics", ("esrs_2",), False),
    ("GDR-T", "ESRS 2", "Targets", ("esrs_2",), False),
    ("E1-1", "ESRS E1", "Transition plan for climate change mitigation", ("transition_plan", "climate"), False),
    ("E1-2", "ESRS E1", "Climate-related risks and scenario analysis", ("climate",), False),
    ("E1-3", "ESRS E1", "Resilience in relation to climate change", ("climate",), False),
    ("E1-4", "ESRS E1", "Policies related to climate change", ("climate",), False),
    ("E1-5", "ESRS E1", "Actions and resources on climate change", ("climate", "transition_plan"), False),
    ("E1-6", "ESRS E1", "Targets related to climate change", ("climate", "transition_plan"), False),
    ("E1-7", "ESRS E1", "Energy consumption and mix", ("climate",), False),
    ("E1-8", "ESRS E1", "Gross scope 1, 2, 3 GHG emissions", ("climate",), False),
    ("E1-9", "ESRS E1", "GHG removals and carbon credits", ("climate",), False),
    ("E1-10", "ESRS E1", "Internal carbon pricing", ("climate",), False),
    ("E1-11", "ESRS E1", "Anticipated financial effects from climate risks and opportunities", ("climate",), True),
)

# Extra English evidence that is too specific to live in the shared lexicon.
_EXTRA: dict[str, tuple[str, ...]] = {
    "BP-1": ("basis for preparation", "grundlage für die erstellung", "base d'établissement"),
    "BP-2": ("phasing-in", "phase-in", "übergangsbestimmung", "disposition transitoire"),
    "GOV-1": ("administrative, management and supervisory", "verwaltungs-, leitungs- und aufsichtsorgane"),
    "GOV-2": ("incentive scheme", "anreizsystem"),
    "GOV-3": ("due diligence", "sorgfaltspflicht"),
    "GOV-4": ("internal control", "interne kontrollen"),
    "SBM-1": ("business model", "geschäftsmodell", "modèle d'entreprise"),
    "SBM-2": ("stakeholder", "interessenträger", "parties prenantes"),
    "SBM-3": ("risks and opportunities", "risiken und chancen"),
    "IRO-1": ("materiality assessment", "wesentlichkeitsanalyse", "évaluation de l'importance"),
    "IRO-2": ("disclosure requirements included", "angabepflichten"),
    "GDR-P": ("policy", "strategie", "politique"),
    "GDR-A": ("action plan", "maßnahmen"),
    "GDR-M": ("metric", "parameter"),
    "GDR-T": ("target", "ziel"),
    "E1-1": ("transition plan", "übergangsplan", "plan de transition"),
    "E1-2": ("scenario analysis", "szenarioanalyse", "analyse de scénarios"),
    "E1-3": ("resilience", "resilienz", "résilience"),
    "E1-4": ("climate policy", "klimapolitik"),
    "E1-5": ("decarbonisation", "dekarbonisierung"),
    "E1-6": ("climate target", "klimaziel", "sbti"),
    "E1-7": ("energy consumption", "energieverbrauch", "consommation d'énergie"),
    "E1-8": ("scope 1", "scope 2", "scope 3", "treibhausgas"),
    "E1-9": ("carbon credit", "ghg removal", "treibhausgasabbau"),
    "E1-10": ("internal carbon price", "internal carbon pricing", "interner co2-preis"),
    "E1-11": ("anticipated financial effects", "erwartete finanzielle effekte"),
}

_TOPIC_PHRASES: dict[str, tuple[str, ...]] = {
    "ESRS E2": ("pollution", "umweltverschmutzung", "pollution", "inquinamento"),
    "ESRS E3": ("water consumption", "wasser", "ressources aquatiques", "acque e risorse marine"),
    "ESRS E5": ("circular economy", "kreislaufwirtschaft", "économie circulaire", "economia circolare"),
    "ESRS S2": ("value chain workers", "arbeitskräfte in der wertschöpfungskette", "travailleurs de la chaîne de valeur"),
    "ESRS S3": ("affected communities", "betroffene gemeinschaften", "communautés touchées"),
    "ESRS S4": ("consumers and end-users", "verbraucher und endnutzer", "consommateurs et utilisateurs finals"),
}

_PHASE_IN_TOPICS = {"ESRS E4", "ESRS S2", "ESRS S3", "ESRS S4"}


def _all_phrases(concepts: tuple[str, ...], extra: tuple[str, ...] = ()) -> tuple[str, ...]:
    found: list[str] = []
    for concept in concepts:
        found.extend(phrases(concept))
    found.extend(extra)
    return tuple(dict.fromkeys(found))


def _near(sentence: str, left: str, right: str, window: int = 90) -> bool:
    """True when both phrases match and sit close together.

    A contents line can glue a topic index to an unrelated 'not material' later
    on the same extracted line. Proximity keeps those apart. Word boundaries
    keep 'not material' from matching 'not materialise' or 'not materially'.
    """

    left_hit = phrase_re(left).search(sentence)
    right_hit = phrase_re(right).search(sentence)
    if not left_hit or not right_hit:
        return False
    return abs(left_hit.start() - right_hit.start()) <= window


def _iter_sentences(pages: list[Page], span):
    for page in evidence_pages(pages, span):
        for sentence in sentences(page):
            yield page.number, sentence


def _cue_pattern(concepts: tuple[str, ...]) -> re.Pattern[str]:
    parts = [phrase_re(phrase).pattern for phrase in _all_phrases(concepts)]
    return re.compile("|".join(parts)) if parts else re.compile(r"(?!)")


def _not_material_sentence(pages: list[Page], topic_phrases: tuple[str, ...], span, rows, cue_re: re.Pattern[str]) -> str:
    cues = _all_phrases(("not_material",))
    for _number, sentence in rows:
        if cue_re.search(sentence) is None:
            continue
        for topic in topic_phrases:
            if any(_near(sentence, topic, cue) for cue in cues):
                return sentence
    return ""


def _status(hits: int, not_material: str, phase_in: str) -> str:
    if not_material:
        return "not material"
    # Naming a datapoint in the sentence that says it is omitted is not evidence.
    if phase_in and hits <= 1:
        return "phase-in omitted"
    if hits >= 2:
        return "evidenced"
    if hits == 1:
        return "thin"
    return "not addressed"


def _phase_in_sentence(pages: list[Page], token: str, span) -> str:
    rx = re.compile(rf"\b(phase-in|phasing-in|transitional provision|übergangsbestimmung|omit|omits|omitted)\b.{{0,80}}\b{re.escape(token)}\b|\b{re.escape(token)}\b.{{0,80}}\b(phase-in|phasing-in|omit|omits|omitted)\b")
    for page in evidence_pages(pages, span):
        for sentence in sentences(page):
            if rx.search(sentence):
                return sentence
    return ""


def detect_version(pages: list[Page]) -> str:
    """Which ESRS set the report says it applies. Article 2 of Regulation 2026/1563."""

    revised = bool(find_phrase(pages, "2026/1563", limit=1) or find_phrase(pages, "revised esrs", limit=1))
    old = bool(find_phrase(pages, "2023/2772", limit=1) or find_phrase(pages, "esrs set 1", limit=1))
    if revised and old:
        return "Names both the 2023 set (2023/2772) and the revised set (2026/1563). For a financial year starting in 2026 the undertaking must state which version it applies."
    if revised:
        return "Revised ESRS, Delegated Regulation (EU) 2026/1563. Mandatory for financial years beginning on or after 1 January 2027; optional for a financial year starting in 2026 if the statement says so."
    if old:
        return "ESRS set adopted by Delegated Regulation (EU) 2023/2772. A financial year starting in 2026 may still use this set, or the revised set, and must say which."
    return "The report does not state whether it applies Delegated Regulation (EU) 2023/2772 or the revised set in Delegated Regulation (EU) 2026/1563."


def material_topics(pages: list[Page], span, rows=None, cue_re: re.Pattern[str] | None = None) -> list[dict]:
    """Topics named next to a double-materiality sentence, or explicitly not material."""

    found_rows = []
    sentence_rows = list(rows) if rows is not None else list(_iter_sentences(pages, span))
    not_material_re = cue_re or _cue_pattern(("not_material",))
    catalogue = [
        ("Climate change", _all_phrases(("climate",))),
        ("Own workforce", _all_phrases(("own_workforce",))),
        ("Biodiversity", _all_phrases(("biodiversity",))),
        ("Business conduct", _all_phrases(("business_conduct",))),
    ]
    dma = _all_phrases(("double_materiality",))
    for name, topic_phrases in catalogue:
        neg = _not_material_sentence(pages, topic_phrases, span, sentence_rows, not_material_re)
        if neg:
            found_rows.append({"Topic": name, "Reading": "not material", "Page": "", "Sentence": neg})
            continue
        for page in evidence_pages(pages, span):
            for sentence in sentences(page):
                if any(_near(sentence, topic, cue, window=240) for topic in topic_phrases for cue in dma):
                    found_rows.append({"Topic": name, "Reading": "named in the materiality disclosure", "Page": str(page.number), "Sentence": sentence[:500]})
                    break
            else:
                continue
            break
    return found_rows


def assess_esrs(pages: list[Page], span, claimed: bool) -> tuple[list[dict], list[dict], str, list[dict]]:
    """Return topic rows, datapoint rows, version text, material topics."""

    version = detect_version(pages) if claimed else "CSRD/ESRS is not claimed, so no ESRS version is read."
    topics_out: list[dict] = []
    if not claimed:
        return topics_out, [], version, []
    sentence_rows = list(_iter_sentences(pages, span))
    not_material_re = _cue_pattern(("not_material",))

    topic_defs = [
        ("ESRS 2", "General disclosures", _all_phrases(("esrs_2", "double_materiality", "sustainability_statement")), False),
        ("ESRS E1", "Climate change", _all_phrases(("climate", "transition_plan")) + ("scope 1", "scope 2", "scope 3"), False),
        ("ESRS E2", "Pollution", _TOPIC_PHRASES["ESRS E2"], False),
        ("ESRS E3", "Water", _TOPIC_PHRASES["ESRS E3"], False),
        ("ESRS E4", "Biodiversity", _all_phrases(("biodiversity",)), True),
        ("ESRS E5", "Resource use and circular economy", _TOPIC_PHRASES["ESRS E5"], False),
        ("ESRS S1", "Own workforce", _all_phrases(("own_workforce",)), False),
        ("ESRS S2", "Workers in the value chain", _TOPIC_PHRASES["ESRS S2"], True),
        ("ESRS S3", "Affected communities", _TOPIC_PHRASES["ESRS S3"], True),
        ("ESRS S4", "Consumers and end-users", _TOPIC_PHRASES["ESRS S4"], True),
        ("ESRS G1", "Business conduct", _all_phrases(("business_conduct",)), False),
    ]
    for topic_id, name, topic_phrases, phase_ok in topic_defs:
        hits = sum(1 for phrase in topic_phrases if find_phrase(pages, phrase, span=span, limit=1, evidence=True))
        neg = _not_material_sentence(pages, topic_phrases, span, sentence_rows, not_material_re)
        phase = _phase_in_sentence(pages, topic_id.lower().replace(" ", ""), span) if phase_ok else ""
        if not phase and phase_ok:
            phase = _phase_in_sentence(pages, name.split()[0].lower(), span)
        status = _status(hits, neg, phase)
        evidence = neg or phase
        hit = first_hit(pages, topic_phrases, span=span, evidence=True)
        topics_out.append(
            {
                "ESRS topic": f"{topic_id} {name}",
                "Status": status,
                "Page": str(hit.page) if hit and not neg else "",
                "Evidence": evidence or (hit.sentence if hit else ""),
            }
        )

    datapoints: list[dict] = []
    climate_not_material = _not_material_sentence(pages, _all_phrases(("climate",)), span, sentence_rows, not_material_re)
    for dp_id, standard, name, concepts, phase_ok in DATAPOINTS:
        evidence_phrases = _all_phrases(concepts, _EXTRA.get(dp_id, ()))
        hits = sum(1 for phrase in evidence_phrases if find_phrase(pages, phrase, span=span, limit=1, evidence=True))
        # A direct "E1-8" or "GOV-1" citation is itself evidence, unless it only
        # appears on a contents or index page.
        neg = climate_not_material if standard == "ESRS E1" else ""
        phase = _phase_in_sentence(pages, dp_id.lower(), span) if phase_ok else ""
        id_hit = find_phrase(pages, dp_id.lower(), span=span, limit=1, evidence=True)
        if id_hit and not phase:
            hits += 1
        status = _status(hits, neg, phase)
        hit = first_hit(pages, evidence_phrases, span=span, evidence=True)
        datapoints.append(
            {
                "Datapoint": dp_id,
                "Standard": standard,
                "Disclosure": name,
                "Status": status,
                "Page": "" if hit is None else str(hit.page),
                "Evidence": (neg or phase or (hit.sentence if hit else "")),
                "XBRL": XBRL_NOTE,
            }
        )
    return topics_out, datapoints, version, material_topics(pages, span, sentence_rows, not_material_re)
