"""Revised ESRS, EU-language terms, and the crosswalk."""

from esg_analyser.analyse import analyse
from esg_analyser.models import Page
from esg_analyser.textutil import normalize


def page(text: str, number: int = 1) -> Page:
    return Page(number, text, normalize(text))


GERMAN = (
    "Die Nachhaltigkeitserklärung wurde im Einklang mit der CSRD erstellt. "
    "Die doppelte Wesentlichkeit umfasst Klimawandel, eigene Belegschaft und Unternehmensführung. "
    "Treibhausgasemissionen Scope 1, Scope 2 und Scope 3 werden nach dem GHG Protocol berichtet. "
    "Der Übergangsplan zielt auf Netto-Null bis 2045. "
    "Biodiversität wurde als nicht wesentlich bewertet."
)


def test_german_double_materiality_paragraph_is_read_as_esrs():
    result = analyse([page(GERMAN)])
    assert result.language == "German"
    assert "csrd" in {item.framework.id for item in result.claimed}
    assert result.maturity > 2
    readings = {row["Topic"]: row["Reading"] for row in result.material_topics}
    assert readings["Climate change"] == "named in the materiality disclosure"
    assert readings["Own workforce"] == "named in the materiality disclosure"
    assert readings["Biodiversity"] == "not material"
    bio = next(row for row in result.esrs_topics if row["ESRS topic"].startswith("ESRS E4"))
    assert bio["Status"] == "not material"
    e1_8 = next(row for row in result.datapoints if row["Datapoint"] == "E1-8")
    assert e1_8["Status"] == "evidenced"
    assert e1_8["XBRL"].startswith("Draft")
    assert any(row["ESRS"] and row["IFRS S1/S2"] and row["GRI"] for row in result.crosswalk)


def test_french_statement_claims_csrd_and_names_the_language():
    text = (
        "La déclaration relative à la durabilité est établie conformément à la CSRD. "
        "Elle applique le principe de la double importance et couvre le changement climatique."
    )
    result = analyse([page(text)])
    assert result.language == "French"
    assert "csrd" in {item.framework.id for item in result.claimed}
    climate = next(row for row in result.esrs_topics if row["ESRS topic"].startswith("ESRS E1"))
    assert climate["Status"] in {"evidenced", "thin"}


def test_esrs_version_is_read_from_the_citation():
    old = analyse([page("Sustainability statement under the CSRD applying Delegated Regulation (EU) 2023/2772.")])
    assert "2023/2772" in old.esrs_version
    revised = analyse([page("Sustainability statement under the CSRD applying Delegated Regulation (EU) 2026/1563.")])
    assert "2026/1563" in revised.esrs_version
    assert "1 January 2027" in revised.esrs_version


def test_not_materialise_is_not_a_materiality_conclusion():
    text = (
        "This CSRD sustainability statement covers climate change. "
        "Many of our scope 3 decarbonisation levers will not materialise until at least 2030."
    )
    result = analyse([page(text)])
    climate = next(row for row in result.esrs_topics if row["ESRS topic"].startswith("ESRS E1"))
    assert climate["Status"] != "not material"


def test_phase_in_omission_is_not_a_silent_gap():
    text = (
        "This CSRD sustainability statement uses the phase-in and omits E1-11 anticipated financial effects "
        "for this first reporting year."
    )
    result = analyse([page(text)])
    row = next(item for item in result.datapoints if item["Datapoint"] == "E1-11")
    assert row["Status"] == "phase-in omitted"


def test_ifrs_report_is_still_not_scored_as_esrs():
    result = analyse([page("This ESG report is prepared with reference to IFRS S1 and IFRS S2. Scope 1 emissions were 10 tCO2e.")])
    assert "csrd" not in {item.framework.id for item in result.claimed}
    assert result.datapoints == []


def test_crosswalk_csv_columns_and_brsr_overlap_label():
    text = (
        "Business Responsibility and Sustainability Report. Section A general disclosures. "
        "Section B management and process. Section C principle-wise performance. "
        "Principle 6. Scope 1 emissions were 12000 tCO2e. Greenhouse gas footprint is assured."
    )
    result = analyse([page(text)], focus="India")
    assert result.crosswalk
    columns = set(result.crosswalk[0])
    assert columns == {"Finding", "Page", "Sentence", "ESRS", "IFRS S1/S2", "GRI", "BRSR", "Equivalence"}
    brsr_rows = [
        row for row in result.crosswalk
        if "brsr" in row["BRSR"].lower() or "greenhouse gas footprint" in row["BRSR"].lower()
    ]
    assert brsr_rows
    assert any("not a" in row["Equivalence"].lower() or "thematic" in row["Equivalence"].lower() or "SEBI" in row["Equivalence"] for row in brsr_rows)
