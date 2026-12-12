"""Official ESRS wording in EU languages, matched with the same word boundaries.

German, French and Italian phrases are taken from the language versions of
Commission Delegated Regulation (EU) 2023/2772 on EUR-Lex (CELEX 32023R2772),
whose standard titles the revised set in Delegated Regulation (EU) 2026/1563
still uses. Swedish phrases follow the Swedish text of ESRS E1 and ESRS 2
(Allmänna upplysningar, hållbarhetsförklaring, klimatförändringar). Danish
phrases follow the same standard's Danish wording (Generelle oplysninger,
bæredygtighedserklæring, klimaændringer). Spanish and Dutch use the titles
published for that regulation: Información general / Cambio climático /
declaración de sostenibilidad / doble importancia, and Algemene toelichtingen /
Klimaatverandering / duurzaamheidsverklaring / dubbele materialiteit.
"""

from __future__ import annotations

from esg_analyser.models import Page
from esg_analyser.textutil import contains

# concept -> language code -> phrases
TERMS: dict[str, dict[str, tuple[str, ...]]] = {
    "sustainability_statement": {
        "en": ("sustainability statement",),
        "de": ("nachhaltigkeitserklärung",),
        "fr": ("déclaration de durabilité", "déclaration relative à la durabilité"),
        "es": ("declaración de sostenibilidad",),
        "it": ("dichiarazione di sostenibilità", "dichiarazione sulla sostenibilità"),
        "nl": ("duurzaamheidsverklaring",),
        "sv": ("hållbarhetsförklaring",),
        "da": ("bæredygtighedserklæring",),
    },
    "double_materiality": {
        "en": ("double materiality",),
        "de": ("doppelte wesentlichkeit",),
        "fr": ("double importance",),
        "es": ("doble importancia",),
        "it": ("doppia rilevanza",),
        "nl": ("dubbele materialiteit",),
        "sv": ("dubbel väsentlighet",),
        "da": ("dobbelt væsentlighed",),
    },
    "impact_materiality": {
        "en": ("impact materiality",),
        "de": ("wesentlichkeit der auswirkungen",),
        "fr": ("importance du point de vue de l'incidence",),
        "es": ("importancia desde el punto de vista de la incidencia",),
        "it": ("rilevanza dell'impatto",),
        "nl": ("impactmaterialiteit",),
        "sv": ("väsentlighet utifrån påverkan",),
        "da": ("væsentlighed med hensyn til indvirkning",),
    },
    "financial_materiality": {
        "en": ("financial materiality",),
        "de": ("finanzielle wesentlichkeit",),
        "fr": ("importance du point de vue financier",),
        "es": ("importancia desde el punto de vista financiero",),
        "it": ("rilevanza finanziaria",),
        "nl": ("financiële materialiteit",),
        "sv": ("finansiell väsentlighet",),
        "da": ("finansiel væsentlighed",),
    },
    "climate": {
        "en": ("climate change",),
        "de": ("klimawandel",),
        "fr": ("changement climatique",),
        "es": ("cambio climático",),
        "it": ("cambiamenti climatici",),
        "nl": ("klimaatverandering",),
        "sv": ("klimatförändringar",),
        "da": ("klimaændringer",),
    },
    "own_workforce": {
        "en": ("own workforce",),
        "de": ("eigene belegschaft",),
        "fr": ("effectifs de l'entreprise",),
        "es": ("personal propio",),
        "it": ("forza lavoro propria",),
        "nl": ("eigen personeel",),
        "sv": ("egen arbetskraft",),
        "da": ("egen arbejdsstyrke",),
    },
    "biodiversity": {
        "en": ("biodiversity",),
        "de": ("biodiversität", "biologische vielfalt"),
        "fr": ("biodiversité",),
        "es": ("biodiversidad",),
        "it": ("biodiversità",),
        "nl": ("biodiversiteit",),
        "sv": ("biologisk mångfald",),
        "da": ("biodiversitet",),
    },
    "business_conduct": {
        "en": ("business conduct",),
        "de": ("unternehmenspolitik", "unternehmensführung"),
        "fr": ("conduite des affaires",),
        "es": ("conducta empresarial",),
        "it": ("condotta delle imprese",),
        "nl": ("zakelijk gedrag",),
        "sv": ("ansvarsfullt företagande",),
        "da": ("forretningsetik",),
    },
    "transition_plan": {
        "en": ("transition plan",),
        "de": ("übergangsplan",),
        "fr": ("plan de transition",),
        "es": ("plan de transición",),
        "it": ("piano di transizione",),
        "nl": ("transitieplan",),
        "sv": ("omställningsplan",),
        "da": ("omstillingsplan",),
    },
    "not_material": {
        "en": ("not material", "is not material"),
        "de": ("nicht wesentlich",),
        "fr": ("n'est pas importante", "ne sont pas importantes", "non importante"),
        "es": ("no es importante", "no son importantes"),
        "it": ("non è rilevante", "non rilevante"),
        "nl": ("niet materieel", "niet van materieel belang"),
        "sv": ("inte är väsentlig", "inte väsentlig"),
        "da": ("ikke væsentlig",),
    },
    "esrs_2": {
        "en": ("esrs 2", "general disclosures"),
        "de": ("allgemeine angaben",),
        "fr": ("informations générales à publier",),
        "es": ("información general",),
        "it": ("informazioni generali",),
        "nl": ("algemene toelichtingen",),
        "sv": ("allmänna upplysningar",),
        "da": ("generelle oplysninger",),
    },
}

LANGUAGE_NAMES = {
    "en": "English",
    "de": "German",
    "fr": "French",
    "es": "Spanish",
    "it": "Italian",
    "nl": "Dutch",
    "sv": "Swedish",
    "da": "Danish",
}

# Short function words. They only break a tie; ESRS terms decide the language.
_MARKERS: dict[str, tuple[str, ...]] = {
    "de": ("und", "der", "die", "für", "nach", "wurde", "nicht"),
    "fr": ("les", "des", "une", "dans", "est", "pour"),
    "es": ("los", "las", "una", "para", "como"),
    "it": ("degli", "delle", "una", "per", "come"),
    "nl": ("het", "een", "van", "voor", "niet"),
    "sv": ("och", "att", "för", "inte", "som"),
    "da": ("og", "at", "for", "ikke", "som"),
    "en": ("the", "and", "of", "with", "for"),
}

SOURCE = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R2772"


def phrases(concept: str, *langs: str) -> tuple[str, ...]:
    table = TERMS.get(concept, {})
    chosen = langs or tuple(table)
    out: list[str] = []
    for lang in chosen:
        out.extend(table.get(lang, ()))
    return tuple(dict.fromkeys(out))


def claim_lexicon() -> dict[str, tuple[str, ...]]:
    """Phrases that mean the report is an ESRS sustainability statement."""

    concepts = ("sustainability_statement", "double_materiality", "esrs_2")
    lexicon: dict[str, list[str]] = {}
    for concept in concepts:
        for lang, items in TERMS[concept].items():
            if lang == "en":
                continue
            lexicon.setdefault(lang, []).extend(items)
    return {lang: tuple(items) for lang, items in lexicon.items()}


def _hits(pages: list[Page], items: tuple[str, ...]) -> int:
    return sum(1 for phrase in items if contains(pages, phrase))


def detect_language(pages: list[Page]) -> str:
    scores: dict[str, float] = {lang: 0.0 for lang in LANGUAGE_NAMES}
    for concept, table in TERMS.items():
        if concept == "not_material":
            continue
        for lang, items in table.items():
            if _hits(pages, items):
                scores[lang] += 1.0
    for lang, markers in _MARKERS.items():
        scores[lang] += 0.15 * _hits(pages, markers)
    best = max(scores, key=scores.get)
    if scores[best] < 0.5:
        return "Not detected"
    others = [
        lang
        for lang, score in scores.items()
        if lang != best and score >= 2 and lang in TERMS["climate"]
    ]
    # A second language counts when it has its own ESRS terms, not only function words.
    second = [
        lang
        for lang in others
        if any(_hits(pages, TERMS[concept].get(lang, ())) for concept in ("climate", "double_materiality", "sustainability_statement", "own_workforce"))
    ]
    name = LANGUAGE_NAMES[best]
    if second:
        extra = ", ".join(LANGUAGE_NAMES[lang] for lang in second)
        return f"{name}, with {extra} ESRS terms"
    return name
